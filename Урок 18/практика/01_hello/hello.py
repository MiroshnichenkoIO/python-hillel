import platform
import socket
import sys


def main() -> None:
    """Привітання."""
    print("Привіт із контейнера!")
    print(f"Python: {sys.version.split()[0]}")
    print(f"ОС: {platform.platform()}")
    print(f"Ім'я машини: {socket.gethostname()}")


if __name__ == "__main__":
    main()
