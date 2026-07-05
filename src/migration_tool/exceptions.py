class MigrationToolError(Exception):
    """Base exception for migration tool failures."""


class DatabaseConnectionError(MigrationToolError):
    """Raised when a database connection cannot be established."""


class DatabaseQueryError(MigrationToolError):
    """Raised when a database query fails."""


class SchemaReadError(MigrationToolError):
    """Raised when table schema cannot be read from information_schema."""


class TypeMappingError(MigrationToolError):
    """Raised when a MySQL column type cannot be mapped to YMatrix."""
