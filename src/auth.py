"""User accounts: passwords and Google sign-in."""
import secrets

from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from errors import AuthError, ValidationError
from storage import Storage, google_accounts, users


def register(username, password):
    """Create an account and return its id."""
    if not isinstance(username, str) or not 3 <= len(username.strip()) <= 50:
        raise ValidationError("Username must be 3 to 50 characters.")
    if not isinstance(password, str) or len(password) < 8:
        raise ValidationError("Password must have at least 8 characters.")
    try:
        with Storage().engine.begin() as db:
            result = db.execute(insert(users).values(
                username=username.strip().lower(),
                password_hash=generate_password_hash(password),
            ))
            return result.inserted_primary_key[0]
    except IntegrityError:
        raise ValidationError("This username is already taken.")


def login(username, password):
    """Return the user id if the username and password match."""
    if isinstance(username, str) and isinstance(password, str):
        with Storage().engine.connect() as db:
            user = db.execute(select(users).where(
                users.c.username == username.strip().lower())).first()
        if user and check_password_hash(user.password_hash, password):
            return user.id
    raise AuthError("Wrong username or password.")


def _verify_google_token(token, client_id):
    """Return the claims of a Google ID token that was issued to this app."""
    if not isinstance(token, str) or not token:
        raise AuthError("Google sign-in failed.")
    try:
        # Checks the signature, expiry, issuer and that the token is for us.
        claims = id_token.verify_oauth2_token(
            token, google_requests.Request(), client_id)
    except TransportError:
        raise AuthError("Could not reach Google. Please try again.")
    except (ValueError, GoogleAuthError):
        raise AuthError("Google sign-in failed.")
    if not claims.get("email_verified"):
        raise AuthError("Your Google email address is not verified.")
    return claims


def google_login(token, client_id):
    """Return the user id for a Google ID token, creating the account if new.

    Accounts are matched on Google's permanent id, never on the email or
    username, so nobody can claim an account by registering an address first.
    """
    claims = _verify_google_token(token, client_id)
    sub, email = claims["sub"], claims["email"].lower()
    by_sub = google_accounts.c.sub == sub
    try:
        with Storage().engine.begin() as db:
            user_id = db.scalar(select(google_accounts.c.user_id).where(by_sub))
            if user_id is not None:
                db.execute(update(google_accounts).where(by_sub).values(email=email))
                return user_id
            user_id = db.execute(insert(users).values(
                username="g-" + secrets.token_hex(16),  # internal, never shown
                password_hash="!",  # matches no password
            )).inserted_primary_key[0]
            db.execute(insert(google_accounts).values(
                sub=sub, user_id=user_id, email=email))
            return user_id
    except IntegrityError:  # the same person signed in twice at once
        with Storage().engine.connect() as db:
            return db.scalar(select(google_accounts.c.user_id).where(by_sub))


def get_username(user_id):
    """The name to show: the email for Google accounts, else the username."""
    with Storage().engine.connect() as db:
        email = db.scalar(select(google_accounts.c.email).where(
            google_accounts.c.user_id == user_id))
        return email or db.scalar(
            select(users.c.username).where(users.c.id == user_id))
