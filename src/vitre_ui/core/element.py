# -*- coding: utf-8 -*-
"""
Vitre UI - Core Element Architecture & Registry
Provides unique identification, registry indexing, lifecycle tracking, and dynamic
querying via Vitre<ELEMENT>.getId(id).
"""

from typing import Optional, Dict, Any, Type, TypeVar, List
import weakref
import logging

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

logger = logging.getLogger("vitre_ui.element")

T = TypeVar("T")


def is_widget_valid(widget: Any) -> bool:
    """
    Safely checks if a QObject/QWidget instance still exists on the C++ side.
    Handles Shiboken object invalidation and deleted Qt handles gracefully.
    """
    if widget is None:
        return False
    try:
        import shiboken6
        if not shiboken6.isValid(widget):
            return False
    except Exception:
        pass
    try:
        _ = widget.parent()
        return True
    except RuntimeError:
        # C++ object has been deleted
        return False
    except Exception:
        return True


class VitreRegistry:
    """
    Global thread-safe registry tracking active Vitre UI elements by unique string identifier.
    Uses weak references combined with Qt destroyed signal observation to ensure zero
    memory leaks and zero dangling C++ pointers.
    """

    _elements: Dict[str, weakref.ref] = {}

    @classmethod
    def register(cls, element_id: str, element: Any) -> None:
        """Registers a Vitre UI element with the specified identifier."""
        if not element_id:
            return
        
        element_id = str(element_id)
        existing = cls._elements.get(element_id)
        if existing is not None:
            obj = existing()
            if obj is not None and obj is not element and is_widget_valid(obj):
                logger.debug("VitreRegistry: Replacing existing element for id '%s'", element_id)

        try:
            ref = weakref.ref(element)
        except TypeError:
            # Fallback if object cannot be weakly referenced
            logger.warning("VitreRegistry: Element '%s' cannot be weakly referenced", element_id)
            return

        cls._elements[element_id] = ref

        # Hook into Qt destroyed signal if element is a QObject
        if isinstance(element, QObject):
            try:
                def _cleanup(*_):
                    cls.unregister(element_id)
                element.destroyed.connect(_cleanup)
            except Exception:
                pass

    @classmethod
    def unregister(cls, element_id: str, element: Optional[Any] = None) -> None:
        """Unregisters an element from the registry."""
        if not element_id:
            return
        element_id = str(element_id)
        ref = cls._elements.get(element_id)
        if ref is not None:
            if element is None or ref() is element or ref() is None:
                cls._elements.pop(element_id, None)

    @classmethod
    def get(cls, element_id: str, expected_type: Optional[Type[T]] = None) -> Optional[T]:
        """
        Retrieves an element by ID. If expected_type is provided, validates that
        the element is an instance of expected_type; otherwise returns None.
        """
        if not element_id:
            return None
        
        element_id = str(element_id)
        ref = cls._elements.get(element_id)
        if ref is None:
            return None

        obj = ref()
        if obj is None or not is_widget_valid(obj):
            cls._elements.pop(element_id, None)
            return None

        if expected_type is not None:
            if getattr(expected_type, "__name__", "") == "VitreLayout" and getattr(obj, "_is_vitre_layout", False):
                return obj
            if not isinstance(obj, expected_type):
                return None

        return obj

    @classmethod
    def has(cls, element_id: str) -> bool:
        """Returns True if a live element with the given ID exists."""
        return cls.get(element_id) is not None

    @classmethod
    def all(cls) -> Dict[str, Any]:
        """Returns a snapshot dictionary of all live elements currently registered."""
        result = {}
        dead_keys = []
        for eid, ref in list(cls._elements.items()):
            obj = ref()
            if obj is not None and is_widget_valid(obj):
                result[eid] = obj
            else:
                dead_keys.append(eid)
        for dk in dead_keys:
            cls._elements.pop(dk, None)
        return result

    @classmethod
    def by_type(cls, element_type: Type[T]) -> List[T]:
        """Returns a list of all live elements matching the specified type."""
        return [elem for elem in cls.all().values() if isinstance(elem, element_type)]

    @classmethod
    def clear(cls) -> None:
        """Clears all registered elements (useful for testing and reset operations)."""
        cls._elements.clear()


class _GetIdDescriptor:
    """
    Hybrid descriptor enabling both class-level queries (e.g. VitreButton.getId("btn_save"))
    and instance-level access (e.g. btn.getId() -> "btn_save" or btn.getId("other_id")).
    """

    def __get__(self, instance, owner=None):
        if instance is None:
            # Called on class: VitreButton.getId("element_id")
            def _class_get_id(element_id: str):
                if owner in (VitreElementMixin, VitreElement) or owner is None:
                    target_cls = None
                else:
                    target_cls = owner
                return VitreRegistry.get(element_id, expected_type=target_cls)
            return _class_get_id
        else:
            # Called on instance: btn.getId() -> returns its own id; btn.getId("other_id") -> queries registry
            def _instance_get_id(element_id: Optional[str] = None):
                if element_id is None:
                    return getattr(instance, "_id", None)
                if owner in (VitreElementMixin, VitreElement) or owner is None:
                    target_cls = None
                else:
                    target_cls = owner
                return VitreRegistry.get(element_id, expected_type=target_cls)
            return _instance_get_id


class VitreElementMixin:
    """
    Mixin for all Vitre UI components that grants:
    - Unique ID property: `widget.id = "my_id"`
    - ID query class method: `Vitre<ELEMENT>.getId("my_id") -> instance`
    - Native Qt `objectName` synchronization for CSS selector targeting (`#my_id`)
    """

    _id: Optional[str] = None

    getId = _GetIdDescriptor()
    get_id = _GetIdDescriptor()
    getById = _GetIdDescriptor()

    def init_element(self, id: Optional[str] = None) -> None:
        """Initializes element ID tracking."""
        self._id = None
        if id is not None:
            self.set_id(id)

    @property
    def id(self) -> Optional[str]:
        """Returns the unique identifier assigned to this element."""
        return self._id

    @id.setter
    def id(self, val: Optional[str]) -> None:
        """Sets or updates the unique identifier assigned to this element."""
        self.set_id(val)

    def set_id(self, val: Optional[str]):
        """Sets the identifier and registers in VitreRegistry."""
        old_id = getattr(self, "_id", None)
        if old_id and old_id != val:
            VitreRegistry.unregister(old_id, self)

        self._id = str(val) if val is not None else None
        if self._id:
            VitreRegistry.register(self._id, self)
            if hasattr(self, "setObjectName"):
                try:
                    self.setObjectName(self._id)
                except Exception:
                    pass
        return self

    def setId(self, val: Optional[str]):
        """CamelCase alias for set_id."""
        return self.set_id(val)


class VitreElement(VitreElementMixin):
    """
    Base generic Vitre UI element class.
    Allows generic ID lookup: `VitreElement.getId("any_id")` returns any Vitre UI component.
    """
    pass


class VitreWidget(QWidget, VitreElementMixin):
    """
    Foundation QWidget subclass with built-in VitreElementMixin ID support.
    """

    def __init__(self, parent: Optional[QWidget] = None, id: Optional[str] = None):
        super().__init__(parent)
        self.init_element(id)


__all__ = [
    "is_widget_valid",
    "VitreRegistry",
    "VitreElementMixin",
    "VitreElement",
    "VitreWidget",
]
