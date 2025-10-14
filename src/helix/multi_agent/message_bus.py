"""In-memory message bus used for agent communication."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Deque, Dict, Iterable, List, MutableMapping, Optional


@dataclass
class Message:
    """Structured message exchanged by agents."""

    message_id: str
    sender: str
    recipients: List[str]
    message_type: str
    priority: str
    payload: Dict[str, object]
    timestamp: datetime
    correlation_id: Optional[str] = None


class MessageBus:
    """Simple publish/subscribe message bus."""

    def __init__(self) -> None:
        self._subscribers: MutableMapping[str, List[Callable[[Message], None]]] = defaultdict(list)
        self._queue: Deque[Message] = deque()

    def publish(self, message: Message) -> None:
        """Publish a message to the bus."""

        self._queue.append(message)

    def subscribe(self, recipient: str, callback: Callable[[Message], None]) -> None:
        """Subscribe a callback for a given recipient."""

        self._subscribers[recipient].append(callback)

    def pump(self, limit: Optional[int] = None) -> int:
        """Deliver queued messages to subscribers.

        Args:
            limit: Optional cap on number of messages processed during this
                pump cycle.
        Returns:
            Number of messages delivered.
        """

        delivered = 0
        while self._queue and (limit is None or delivered < limit):
            message = self._queue.popleft()
            delivered += 1
            targets = message.recipients or ["*"]
            callbacks: Iterable[Callable[[Message], None]] = []
            for target in targets:
                callbacks = list(self._subscribers.get(target, [])) + list(callbacks)
            for callback in callbacks:
                callback(message)
        return delivered

    def pending(self) -> int:
        """Return the number of pending messages."""

        return len(self._queue)
