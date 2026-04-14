"""WSGI entrypoint for production servers such as uWSGI or Gunicorn."""

from app import app


if __name__ == "__main__":
    app.run()
