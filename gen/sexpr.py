"""Minimal KiCad S-expression reader/writer."""


class Sym(str):
    """Bare (unquoted) token."""


def parse(text):
    stack, i, n = [[]], 0, len(text)
    while i < n:
        c = text[i]
        if c == "(":
            stack.append([])
            i += 1
        elif c == ")":
            done = stack.pop()
            stack[-1].append(done)
            i += 1
        elif c == '"':
            j, buf = i + 1, []
            while text[j] != '"':
                if text[j] == "\\":
                    buf.append({"n": "\n", "t": "\t"}.get(text[j + 1], text[j + 1]))
                    j += 2
                else:
                    buf.append(text[j])
                    j += 1
            stack[-1].append("".join(buf))
            i = j + 1
        elif c.isspace():
            i += 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in "()":
                j += 1
            stack[-1].append(Sym(text[i:j]))
            i = j
    return stack[0][0]


def _atom(a):
    if isinstance(a, Sym):
        return str(a)
    if isinstance(a, bool):
        return "yes" if a else "no"
    if isinstance(a, float):
        s = f"{a:.6f}".rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s
    if isinstance(a, int):
        return str(a)
    return '"' + str(a).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def _flat(node, memo):
    if not isinstance(node, list):
        return _atom(node)
    k = id(node)
    if k not in memo:
        memo[k] = "(" + " ".join(_flat(c, memo) for c in node) + ")"
    return memo[k]


def dump(node, indent=0, memo=None):
    """Serialize; short lists stay on one line."""
    if not isinstance(node, list):
        return _atom(node)
    memo = {} if memo is None else memo
    flat = _flat(node, memo)
    if len(flat) < 100 and not any(isinstance(c, list) and any(isinstance(g, list) for g in c) for c in node):
        return flat
    pad = "\t" * (indent + 1)
    out = "(" + _atom(node[0])
    rest = node[1:]
    k = 0
    while k < len(rest) and not isinstance(rest[k], list):
        out += " " + _atom(rest[k])
        k += 1
    for c in rest[k:]:
        out += "\n" + pad + dump(c, indent + 1, memo)
    return out + "\n" + "\t" * indent + ")"


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def first(node, key, default=None):
    r = find(node, key)
    return r[0] if r else default
