import tkinter as tk

from ezcad_auto_layout.app import AutoLayoutApp


def main() -> None:
    root = tk.Tk()
    root.geometry("1100x720")
    AutoLayoutApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
