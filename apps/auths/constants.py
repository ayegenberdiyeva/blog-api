"""User field constraints shared by the model and API."""

NAME_MAX_LENGTH = 50
EMAIL_MAX_LENGTH = 254

ACCESS_TOKEN_HEADER = "X-Access-Token"
REFRESH_TOKEN_HEADER = "X-Refresh-Token"
INVALID_LOGIN_MESSAGE = "Invalid email or password."
