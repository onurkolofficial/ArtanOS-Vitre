/**
 * LinOS Hesap Makinesi (Calculator) Application Module
 * Normal ve Gelişmiş (bilimsel) modları destekler.
 */
class LinOSCalculator {
  constructor(shell) {
    this.shell = shell;
    this.expr = '';
    this.mode = 'normal';
    this.ans = '0';
    this._boundKeys = null;
  }

  render(container) {
    container.innerHTML = `
      <div class="calc-app">
        <div class="calc-mode-switch" id="calc-mode-switch">
          <button type="button" data-mode="normal" class="active">Normal</button>
          <button type="button" data-mode="advanced">Gelişmiş</button>
        </div>

        <div class="calc-display">
          <div class="calc-expr" id="calc-expr">0</div>
          <div class="calc-result" id="calc-result">= 0</div>
        </div>

        <div class="calc-keys" id="calc-keys"></div>
      </div>
    `;

    this.elExpr = container.querySelector('#calc-expr');
    this.elResult = container.querySelector('#calc-result');
    this.elKeys = container.querySelector('#calc-keys');

    container.querySelectorAll('#calc-mode-switch button').forEach((btn) => {
      btn.addEventListener('click', () => this.setMode(btn.dataset.mode, container));
    });

    this.setMode(this.mode, container);
    this.updateDisplay();

    // Keyboard support (only while this window / calculator is focused)
    this._boundKeys = (e) => this.handleKey(e);
    document.addEventListener('keydown', this._boundKeys);
  }

  // ---- Button layout definitions ------------------------------------------
  _normalKeys() {
    return [
      { l: 'C', v: 'C', c: 'ctrl' },
      { l: '⌫', v: '⌫', c: 'ctrl' },
      { l: '±', v: '±', c: 'ctrl' },
      { l: '÷', v: '/', c: 'op' },

      { l: '7', v: '7', c: 'num' },
      { l: '8', v: '8', c: 'num' },
      { l: '9', v: '9', c: 'num' },
      { l: '×', v: '*', c: 'op' },

      { l: '4', v: '4', c: 'num' },
      { l: '5', v: '5', c: 'num' },
      { l: '6', v: '6', c: 'num' },
      { l: '−', v: '-', c: 'op' },

      { l: '1', v: '1', c: 'num' },
      { l: '2', v: '2', c: 'num' },
      { l: '3', v: '3', c: 'num' },
      { l: '+', v: '+', c: 'op' },

      { l: '%', v: '%', c: 'op' },
      { l: '0', v: '0', c: 'num' },
      { l: '.', v: '.', c: 'num' },
      { l: '=', v: '=', c: 'eq' }
    ];
  }

  _advancedKeys() {
    return [
      { l: 'sin', v: 'sin(', c: 'fn' },
      { l: 'cos', v: 'cos(', c: 'fn' },
      { l: 'tan', v: 'tan(', c: 'fn' },
      { l: 'xʸ', v: '^', c: 'op' },

      { l: 'log', v: 'log(', c: 'fn' },
      { l: 'ln', v: 'ln(', c: 'fn' },
      { l: '√', v: 'sqrt(', c: 'fn' },
      { l: 'x²', v: '^2', c: 'fn' },

      { l: 'π', v: 'π', c: 'const' },
      { l: 'e', v: 'e', c: 'const' },
      { l: '1/x', v: '1/', c: 'fn' },
      { l: 'mod', v: '%', c: 'op' },

      { l: '|x|', v: 'abs(', c: 'fn' },
      { l: 'n!', v: '!', c: 'fn' },
      { l: '(', v: '(', c: 'paren' },
      { l: ')', v: ')', c: 'paren' }
    ];
  }

  setMode(mode, container) {
    this.mode = mode;
    const wrap = container || document;
    wrap.querySelectorAll('#calc-mode-switch button').forEach((b) => {
      b.classList.toggle('active', b.dataset.mode === mode);
    });

    this.elKeys.innerHTML = '';
    const advanced = mode === 'advanced' ? this._advancedKeys() : [];
    const pad = this._normalKeys();

    if (advanced.length) {
      const fnGrid = document.createElement('div');
      fnGrid.className = 'calc-fn-grid';
      advanced.forEach((b) => fnGrid.appendChild(this._makeButton(b)));
      this.elKeys.appendChild(fnGrid);
    }

    const padGrid = document.createElement('div');
    padGrid.className = 'calc-pad-grid';
    pad.forEach((b) => padGrid.appendChild(this._makeButton(b)));
    this.elKeys.appendChild(padGrid);
  }

  _makeButton(b) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `calc-key calc-${b.c}`;
    btn.textContent = b.l;
    btn.addEventListener('click', () => this.press(b.v));
    return btn;
  }

  // ---- Input handling ------------------------------------------------------
  press(v) {
    switch (v) {
      case 'C':
        this.expr = '';
        break;
      case '⌫':
        this.expr = this.expr.slice(0, -1);
        break;
      case '±':
        this._toggleSign();
        return;
      case '=':
        this._evaluate();
        this.updateDisplay();
        return;
      case '.':
        if (this._currentNumberHasDecimal()) return;
        this.expr += '.';
        break;
      case '+':
      case '-':
      case '*':
      case '/':
      case '%':
      case '^':
        this._appendOperator(v);
        break;
      case '(':
      case ')':
        this.expr += v;
        break;
      case 'π':
      case 'e':
        this.expr += v;
        break;
      default:
        if (v.endsWith('(')) {
          this.expr += v;
        } else if (v === '!') {
          this.expr += '!';
        } else if (v === '1/') {
          this.expr += '1/(';
        } else if (v === '^2') {
          this.expr += '^2';
        } else {
          this.expr += v;
        }
    }
    this._livePreview();
    this.updateDisplay();
  }

  _appendOperator(op) {
    if (this.expr === '') {
      if (op === '-') this.expr = '-';
      return;
    }
    const last = this.expr.slice(-1);
    if ('+-*/%^'.includes(last)) {
      this.expr = this.expr.slice(0, -1) + op;
    } else {
      this.expr += op;
    }
  }

  _currentNumberHasDecimal() {
    const tokens = this.expr.split(/[+\-*/%^()]/);
    const cur = tokens[tokens.length - 1];
    return cur.includes('.');
  }

  _toggleSign() {
    // Wrap the current trailing number in negation or unwrap if already negated.
    const m = this.expr.match(/(-?\d*\.?\d+)$/);
    if (!m) return;
    const num = m[1];
    const start = this.expr.length - num.length;
    if (num.startsWith('-')) {
      this.expr = this.expr.slice(0, start) + num.slice(1);
    } else {
      this.expr = this.expr.slice(0, start) + '-' + num;
    }
  }

  handleKey(e) {
    if (!this.elExpr || !this.elExpr.isConnected) {
      document.removeEventListener('keydown', this._boundKeys);
      return;
    }
    const k = e.key;
    if (k >= '0' && k <= '9') {
      this.press(k);
    } else if (k === '.') {
      this.press('.');
    } else if (k === '+' || k === '-' || k === '*' || k === '/' || k === '%' || k === '^') {
      this.press(k);
    } else if (k === '(' || k === ')') {
      this.press(k);
    } else if (k === 'Enter' || k === '=') {
      e.preventDefault();
      this.press('=');
    } else if (k === 'Backspace') {
      this.press('⌫');
    } else if (k === 'Escape') {
      this.press('C');
    } else if (k === 'p' || k === 'P') {
      this.press('π');
    } else if (k === 'e' || k === 'E') {
      this.press('e');
    }
  }

  // ---- Evaluation engine (shunting-yard -> RPN) ---------------------------
  _tokenize(str) {
    const tokens = [];
    let i = 0;
    const isDigit = (c) => c >= '0' && c <= '9';
    while (i < str.length) {
      const c = str[i];
      if (c === 'π') { tokens.push({ t: 'num', v: Math.PI }); i++; continue; }
      if (c === 'e') { tokens.push({ t: 'num', v: Math.E }); i++; continue; }
      if (isDigit(c) || c === '.') {
        let num = '';
        while (i < str.length && (isDigit(str[i]) || str[i] === '.')) num += str[i++];
        tokens.push({ t: 'num', v: parseFloat(num) });
        continue;
      }
      if ('+-*/%^'.includes(c)) { tokens.push({ t: 'op', v: c }); i++; continue; }
      if (c === '(') { tokens.push({ t: 'lp' }); i++; continue; }
      if (c === ')') { tokens.push({ t: 'rp' }); i++; continue; }
      if (c === '!') { tokens.push({ t: 'fact' }); i++; continue; }
      // function names
      const fnMatch = str.slice(i).match(/^(sin|cos|tan|asin|acos|atan|log|ln|sqrt|abs|exp)/);
      if (fnMatch) {
        tokens.push({ t: 'fn', v: fnMatch[1] });
        i += fnMatch[1].length;
        continue;
      }
      // skip unknown
      i++;
    }
    return tokens;
  }

  _toRPN(tokens) {
    const out = [];
    const ops = [];
    const prec = { '+': 1, '-': 1, '*': 2, '/': 2, '%': 2, '^': 3, 'u-': 4, '!': 5 };
    const rightAssoc = { '^': true, 'u-': true };

    for (let idx = 0; idx < tokens.length; idx++) {
      const tok = tokens[idx];
      if (tok.t === 'num') {
        out.push(tok);
      } else if (tok.t === 'fn') {
        ops.push(tok);
      } else if (tok.t === 'lp') {
        ops.push(tok);
      } else if (tok.t === 'rp') {
        while (ops.length && ops[ops.length - 1].t !== 'lp') out.push(ops.pop());
        if (ops.length && ops[ops.length - 1].t === 'lp') ops.pop();
        if (ops.length && ops[ops.length - 1].t === 'fn') out.push(ops.pop());
      } else if (tok.t === 'fact') {
        out.push(tok);
      } else if (tok.t === 'op') {
        let op = tok.v;
        // Detect unary minus
        if (op === '-' && (idx === 0 || ['op', 'lp'].includes(tokens[idx - 1].t))) {
          op = 'u-';
        }
        while (ops.length) {
          const top = ops[ops.length - 1];
          if (top.t === 'fn' || top.t === 'lp' || top.t === 'fact') break;
          const topOp = top.t === 'op' ? top.v : '';
          const topPrec = prec[topOp] !== undefined ? prec[topOp] : 0;
          const curPrec = prec[op];
          if (topPrec > curPrec || (topPrec === curPrec && !rightAssoc[op])) {
            out.push(ops.pop());
          } else break;
        }
        ops.push({ t: 'op', v: op });
      }
    }
    while (ops.length) out.push(ops.pop());
    return out;
  }

  _evalRPN(rpn) {
    const st = [];
    const fact = (n) => {
      if (n < 0) throw new Error('Negatif faktöriyel');
      let r = 1;
      for (let i = 2; i <= n; i++) r *= i;
      return r;
    };
    const deg = (x) => (x * Math.PI) / 180;

    for (const tok of rpn) {
      if (tok.t === 'num') st.push(tok.v);
      else if (tok.t === 'fact') {
        const a = st.pop();
        if (a === undefined || !Number.isInteger(a)) throw new Error('Tam sayı gerek');
        st.push(fact(a));
      } else if (tok.t === 'op') {
        if (tok.v === 'u-') {
          const a = st.pop();
          st.push(-a);
          continue;
        }
        const b = st.pop();
        const a = st.pop();
        if (a === undefined || b === undefined) throw new Error('Eksik işlenen');
        switch (tok.v) {
          case '+': st.push(a + b); break;
          case '-': st.push(a - b); break;
          case '*': st.push(a * b); break;
          case '/': if (b === 0) throw new Error('Sıfıra bölme'); st.push(a / b); break;
          case '%': if (b === 0) throw new Error('Mod sıfır'); st.push(a % b); break;
          case '^': st.push(Math.pow(a, b)); break;
          default: throw new Error('Bilinmeyen işlem');
        }
      } else if (tok.t === 'fn') {
        const a = st.pop();
        if (a === undefined) throw new Error('Eksik işlenen');
        switch (tok.v) {
          case 'sin': st.push(Math.sin(deg(a))); break;
          case 'cos': st.push(Math.cos(deg(a))); break;
          case 'tan': st.push(Math.tan(deg(a))); break;
          case 'asin': st.push((Math.asin(a) * 180) / Math.PI); break;
          case 'acos': st.push((Math.acos(a) * 180) / Math.PI); break;
          case 'atan': st.push((Math.atan(a) * 180) / Math.PI); break;
          case 'log': st.push(Math.log10(a)); break;
          case 'ln': st.push(Math.log(a)); break;
          case 'sqrt': if (a < 0) throw new Error('Kök negatif'); st.push(Math.sqrt(a)); break;
          case 'abs': st.push(Math.abs(a)); break;
          case 'exp': st.push(Math.exp(a)); break;
          default: throw new Error('Bilinmeyen fonksiyon');
        }
      }
    }
    if (st.length !== 1) throw new Error('Geçersiz ifade');
    return st[0];
  }

  _evaluate() {
    if (this.expr.trim() === '') return;
    try {
      const balanced = this._autoCloseParens(this.expr);
      const tokens = this._tokenize(balanced);
      const rpn = this._toRPN(tokens);
      const result = this._evalRPN(rpn);
      if (!Number.isFinite(result)) throw new Error('Tanımsız sonuç');
      this.ans = this._format(result);
      // Replace the evaluated expression with the answer for continued calc
      this.expr = this._format(result);
    } catch (err) {
      this.expr = '';
      this.ans = '0';
      this._error = err.message;
    }
  }

  _autoCloseParens(str) {
    let open = 0;
    for (const c of str) {
      if (c === '(') open++;
      else if (c === ')') open--;
    }
    return str + (open > 0 ? ')'.repeat(open) : '');
  }

  _livePreview() {
    if (this.expr.trim() === '') { this.ans = '0'; return; }
    try {
      const rpn = this._toRPN(this._tokenize(this._autoCloseParens(this.expr)));
      const r = this._evalRPN(rpn);
      this.ans = Number.isFinite(r) ? this._format(r) : '0';
      this._error = null;
    } catch (e) {
      this.ans = '0';
    }
  }

  // ---- Display -------------------------------------------------------------
  _displayExpr() {
    if (this.expr === '') return '0';
    return this.expr
      .replace(/\*/g, '×')
      .replace(/\//g, '÷')
      .replace(/-/g, '−')
      .replace(/\^2/g, '²')
      .replace(/\^/g, '^');
  }

  _format(n) {
    if (!Number.isFinite(n)) return '0';
    let r = parseFloat(n.toPrecision(12));
    if (Number.isInteger(r)) return String(r);
    // Trim trailing zeros
    return String(parseFloat(r.toFixed(10)));
  }

  updateDisplay() {
    if (!this.elExpr) return;
    this.elExpr.textContent = this._displayExpr();
    if (this._error) {
      this.elResult.textContent = 'Hata: ' + this._error;
      this.elResult.classList.add('calc-error');
    } else {
      this.elResult.textContent = '= ' + this.ans;
      this.elResult.classList.remove('calc-error');
    }
  }
}

window.LinOSCalculator = LinOSCalculator;
