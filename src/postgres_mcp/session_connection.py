"""Session-based database connection manager for SSE/HTTP transport."""

import logging
from typing import Dict
from typing import Optional

from .sql import DbConnPool

logger = logging.getLogger(__name__)


class SessionConnectionManager:
    """Manage database connections per MCP session.

    Each session can have its own database connection, allowing
    project isolation when using SSE or HTTP transport.
    """

    _connections: Dict[str, DbConnPool]

    def __init__(self):
        self._connections = {}

    async def get_connection(self, session_id: str, database_uri: Optional[str] = None) -> Optional[DbConnPool]:
        """Get or create a database connection for a session.

        Args:
            session_id: Unique session identifier
            database_uri: Database connection URI. If None, returns existing connection.

        Returns:
            DbConnPool for the session, or None if no connection exists/created
        """
        # Return existing connection if available
        if session_id in self._connections:
            return self._connections[session_id]

        # Create new connection if URI provided
        if database_uri:
            pool = DbConnPool(connection_url=database_uri)
            try:
                await pool.pool_connect()
                self._connections[session_id] = pool
                logger.info(f"Created database connection for session {session_id}")
                return pool
            except Exception as e:
                logger.error(f"Failed to create connection for session {session_id}: {e}")
                return None

        return None

    async def close_connection(self, session_id: str) -> None:
        """Close and remove a session's database connection.

        Args:
            session_id: Session identifier to close
        """
        if session_id in self._connections:
            try:
                await self._connections[session_id].close()
                logger.info(f"Closed database connection for session {session_id}")
            except Exception as e:
                logger.warning(f"Error closing connection for session {session_id}: {e}")
            finally:
                del self._connections[session_id]

    async def close_all(self) -> None:
        """Close all session connections."""
        for session_id in list(self._connections.keys()):
            await self.close_connection(session_id)

    def has_connection(self, session_id: str) -> bool:
        """Check if a session has an active connection."""
        return session_id in self._connections


# Global instance for SSE/HTTP sessions
session_connection_manager = SessionConnectionManager()
