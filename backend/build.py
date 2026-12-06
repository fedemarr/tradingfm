"""Apply versioned schema before deploying a hosted API. Never reset the budget."""

from alembic import command
from alembic.config import Config

if __name__ == "__main__":
    command.upgrade(Config("alembic.ini"), "head")
