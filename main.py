import customtkinter as ctk

from ezcad_auto_layout.app import AutoLayoutApp


def main() -> None:
    root = ctk.CTk()
    root.geometry("390x380")
    AutoLayoutApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
