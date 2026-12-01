"""The seam to the lock system: one adapter per vendor (hub d45, b34).

Smart Building is the only place that speaks a lock vendor's protocol. Until a vendor is chosen,
the simulated lock system issues a PIN and an id and remembers nothing else.
"""

import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar, Protocol


@dataclass(frozen=True)
class IssuedKey:
    """What the lock system answered: its id for the key and, for code locks, the PIN."""

    remote_id: str
    pin: str | None


class LockSystem(Protocol):
    """A vendor's lock system. Both calls must be safe to repeat."""

    name: ClassVar[str]

    async def issue(
        self, *, room_code: str, valid_from: datetime, valid_until: datetime
    ) -> IssuedKey:
        """Create a key for ``room_code`` valid in the window."""
        ...

    async def revoke(self, remote_id: str) -> None:
        """Withdraw the key; one the system does not know counts as withdrawn."""
        ...


class SimulatedLockSystem:
    """Stands in for a vendor until one is chosen (b34)."""

    name: ClassVar[str] = "simulator"

    async def issue(
        self, *, room_code: str, valid_from: datetime, valid_until: datetime
    ) -> IssuedKey:
        """A random six-digit PIN and a random id."""
        return IssuedKey(remote_id=uuid.uuid4().hex, pin=f"{secrets.randbelow(1_000_000):06d}")

    async def revoke(self, remote_id: str) -> None:
        """Nothing to do in the simulator."""
        return None


def lock_system() -> LockSystem:
    """The lock system in use."""
    return SimulatedLockSystem()
