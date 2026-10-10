"""
Vitre Desktop Environment - Event Bus
Decoupled Publish/Subscribe system for IPC, UI events, and daemon signals.
"""

from typing import Callable, Dict, List, Any
import logging

logger = logging.getLogger("Artan Linux.EventBus")


class EventBus:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(EventBus, cls).__new__(cls)
            cls._instance._subscribers: Dict[str, List[Callable[..., None]]] = {}
        return cls._instance

    def subscribe(self, event_name: str, callback: Callable[..., None]) -> None:
        if event_name not in self._subscribers:
            self._subscribers[event_name] = []
        if callback not in self._subscribers[event_name]:
            self._subscribers[event_name].append(callback)

    on = subscribe

    def unsubscribe(self, event_name: str, callback: Callable[..., None]) -> None:
        if event_name in self._subscribers and callback in self._subscribers[event_name]:
            self._subscribers[event_name].remove(callback)

    off = unsubscribe

    def emit(self, event_name: str, *args: Any, **kwargs: Any) -> None:
        if event_name in self._subscribers:
            dead_callbacks = []
            for callback in list(self._subscribers[event_name]):
                try:
                    callback(*args, **kwargs)
                except RuntimeError as e:
                    if "Internal C++ object" in str(e) or "already deleted" in str(e):
                        dead_callbacks.append(callback)
                    else:
                        logger.error(f"Error handling event '{event_name}': {e}", exc_info=True)
                except Exception as e:
                    logger.error(f"Error handling event '{event_name}': {e}", exc_info=True)

            for dead in dead_callbacks:
                self.unsubscribe(event_name, dead)

    publish = emit


bus = EventBus()
