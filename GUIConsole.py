import sys
import dearpygui.dearpygui as dpg


class Term:
    def __init__(self, terminal):
        self.terminal = terminal
        self.original_stdout = sys.stdout
        self.original_stderr = sys.stderr

    def write(self, message, is_error=False):

        if is_error:
            self.original_stderr.write(message)
            color = (255, 80, 80, 255)
        else:
            self.original_stdout.write(message)
            color = (220, 220, 220, 255)

        if message == "\n":
            return

        if dpg.is_dearpygui_running():
            dpg.add_text(message.rstrip("\n"), parent=self.terminal, color=color, wrap=0)

            # Auto-scroll to the bottom
            dpg.set_y_scroll(self.terminal, dpg.get_y_scroll_max(self.terminal))

    def flush(self):
        self.original_stdout.flush()
        self.original_stderr.flush()


class ErrorStream:
    def __init__(self, console):
        self.console = console

    def write(self, message):
        self.console.write(message, is_error=True)

    def flush(self):
        self.console.flush()