from sqlalchemy import LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class StoredFile(Base):
    """An uploaded file. The database holds the contents, because the free host
    wipes its disk on every restart and has no private storage of its own.

    Never serve a file by this id alone: go through the row that owns it, so an
    ID document cannot be opened as if it were a profile photo.
    """

    __tablename__ = "stored_files"

    content_type: Mapped[str] = mapped_column(String(50))
    # Loaded only when it is read, so listing rows never pulls whole files.
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
