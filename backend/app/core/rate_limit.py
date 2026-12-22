from slowapi import Limiter
from slowapi.util import get_remote_address

# Counts are kept in memory, which is correct for one API process.
# With several workers, pass storage_uri="redis://..." so they share counts.
limiter = Limiter(key_func=get_remote_address)

LOGIN_LIMIT = "5/minute"
REGISTER_LIMIT = "10/minute"
