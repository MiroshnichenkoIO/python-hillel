"""Точка входу: запускає застосунок, зібраний фабрикою."""

from mvc import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
