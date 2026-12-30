"""Create a user from the terminal, such as the first admin.

  python -m api.create_user sahil admin
"""
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from api import db
from api.auth import NewUser, create_user


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("Usage: python -m api.create_user USERNAME officer|admin")
    password = getpass.getpass("Password (at least 10 characters, not shown while typing): ")
    if password != getpass.getpass("Type it again: "):
        sys.exit("The passwords are different.")
    try:
        user = NewUser(username=sys.argv[1], password=password, role=sys.argv[2])
    except ValidationError as error:  # print only the message, never the password
        sys.exit("\n".join(f"{e['loc'][0]}: {e['msg']}" for e in error.errors()))
    db.upgrade()
    try:
        with db.transaction() as conn:
            user_id = create_user(conn, user.username, user.password, user.role)
            db.log(conn, user_id, f"created {user.role} {user.username} from the terminal")
    except IntegrityError:
        sys.exit("This username is already taken.")
    print(f"Created {user.role} {user.username}.")


if __name__ == "__main__":
    main()
