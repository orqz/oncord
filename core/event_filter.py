# SPDX-License-Identifier: GPL-3.0-or-later
"""Skips on_dispatch calls for gateway events a plugin ignores: there are hundreds a minute.

A plugin can list its events: EVENTS = ("MESSAGE_CREATE", "MESSAGE_UPDATE"). Without that, on_dispatch's source is
followed for each event name. Only if every path returns without doing anything is the event skipped.
"""

import ast
import inspect
import tokenize

import oncord_api

MESSAGE_EVENTS = ("MESSAGE_CREATE", "MESSAGE_UPDATE")  # what oncord_api.messages_in() looks at
_PLAIN_TYPES = {"dict", "list", "str", "tuple"}


class _DoesSomething(Exception):
    """Reached code that has to run."""


class EventFilter:
    """wants(event) for one plugin. source: the file's text as loaded, since an update may replace the
    file."""

    def __init__(self, plugin, source):
        self.events = getattr(plugin, "EVENTS", None)
        self._plugin = plugin
        self._function = getattr(plugin, "on_dispatch", None)
        self._source = source
        self._answers = {}
        self._body = None  # on_dispatch's statements; () if it can't be followed

    def wants(self, event):
        if self.events is not None:
            return event in self.events
        if event not in self._answers:
            self._answers[event] = not self._ignores(event)
        return self._answers[event]

    def _ignores(self, event):
        if self._body is None:
            self._read_function()
        if not self._body:
            return False
        try:
            self._ends(self._body, event)
            return True
        except _DoesSomething:
            return False

    def _read_function(self):
        self._body = ()
        fn, self._source, source = self._function, None, self._source
        if (
            not inspect.isfunction(fn)
            or fn.__globals__ is not vars(self._plugin)  # defined in another module
            or inspect.isgeneratorfunction(fn)
            or hasattr(fn, "__wrapped__")
        ):
            return
        try:
            lines = [line + "\n" for line in source.split("\n")[fn.__code__.co_firstlineno - 1 :]]
            (node,) = ast.parse("".join(inspect.getblock(lines))).body
        except (SyntaxError, ValueError, tokenize.TokenError):
            return
        if (
            not isinstance(node, ast.FunctionDef)
            or node.name != "on_dispatch"
            or node.decorator_list
            or fn.__code__.co_varnames[: fn.__code__.co_argcount] != tuple(a.arg for a in node.args.args)
            or len(node.args.args) != 2
        ):
            return
        self._event, self._data = (a.arg for a in node.args.args)
        self._body = node.body

    def _ends(self, statements, event):
        """True if every path through these statements returns, False if one falls through."""
        for s in statements:
            if isinstance(s, ast.Return):
                if s.value is None or (isinstance(s.value, ast.Constant) and s.value.value in (None, False)):
                    return True
                raise _DoesSomething
            if isinstance(s, ast.If):
                # a list, not a generator: every branch has to be checked
                if all([self._ends(s.body if way else s.orelse, event) for way in self._truth(s.test, event)]):
                    return True
            elif isinstance(s, ast.For) and self._is_messages_in(s.iter) and event not in MESSAGE_EVENTS:
                if self._ends(s.orelse, event):
                    return True
            elif not (isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))):
                raise _DoesSomething
        return False

    def _truth(self, test, event):
        """The values a condition can have for this event: {True}, {False} or both."""
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            return {not way for way in self._truth(test.operand, event)}
        if isinstance(test, ast.BoolOp):
            decides = isinstance(test.op, ast.Or)  # the value that short-circuits
            ways = set()
            for part in test.values:
                answers = self._truth(part, event)
                ways |= answers & {decides}
                if answers == {decides}:
                    return ways
            return ways | {not decides}
        if isinstance(test, ast.Compare) and len(test.ops) == 1:
            return {self._compare(test.left, test.ops[0], test.comparators[0], event)}
        if self._is_type_check(test):
            return {True, False}
        raise _DoesSomething

    def _compare(self, left, op, right, event):
        left, right = self._value(left, event), self._value(right, event)
        if isinstance(op, (ast.Eq, ast.NotEq)):
            return (left == right) is isinstance(op, ast.Eq)
        if isinstance(op, (ast.In, ast.NotIn)) and isinstance(left, str):
            return (left in right) is isinstance(op, ast.In)
        raise _DoesSomething

    def _value(self, node, event):
        """The event's name, or string literals."""
        if isinstance(node, ast.Name) and node.id == self._event:
            return event
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            return tuple(self._value(item, event) for item in node.elts)
        raise _DoesSomething

    def _is_type_check(self, node):
        """isinstance(data, dict) and the like."""
        if not (self._is_call(node, "isinstance", self._data)) or "isinstance" in self._function.__globals__:
            return False
        kinds = node.args[1].elts if isinstance(node.args[1], ast.Tuple) else [node.args[1]]
        return all(
            isinstance(k, ast.Name) and k.id in _PLAIN_TYPES and k.id not in self._function.__globals__ for k in kinds
        )

    def _is_messages_in(self, node):
        """messages_in(event, data), which is empty for anything but a message event."""
        return (
            self._is_call(node, "messages_in", self._event)
            and isinstance(node.args[1], ast.Name)
            and node.args[1].id == self._data
            and self._function.__globals__.get("messages_in") is oncord_api.messages_in
        )

    @staticmethod
    def _is_call(node, name, first):
        return (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == name
            and not node.keywords
            and len(node.args) == 2
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == first
        )
