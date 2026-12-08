"""Own delayed Tk callbacks by widget lifetime; all calls stay on the Tk thread."""
import tkinter as tk


def owned_after(widget, delay, callback):
    state = getattr(widget, '_koa_owned_after', None)
    if state is None:
        state = {'pending': set(), 'closed': False}
        widget._koa_owned_after = state

        def cleanup(event):
            if event.widget is not widget:
                return
            state['closed'] = True
            for token in tuple(state['pending']):
                try:
                    widget.after_cancel(token)
                except tk.TclError:
                    # Tcl may already be tearing down the interpreter.
                    pass
            state['pending'].clear()

        widget.bind('<Destroy>', cleanup, add='+')
    if state['closed']:
        return None
    def invoke():
        state['pending'].discard(token)
        if not state['closed']:
            callback()
    token = widget.after(delay, invoke)
    state['pending'].add(token)
    return token


def cancel_owned_after(widget, token):
    if token is None:
        return
    state = getattr(widget, '_koa_owned_after', None)
    if state is not None and token in state['pending']:
        widget.after_cancel(token)
        state['pending'].discard(token)
