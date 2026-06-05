ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": {
        "chat:send",
        "session:read:all",
        "session:manage:all",
        "knowledge:read",
        "knowledge:write",
        "knowledge:reindex",
        "user:manage",
        "observability:read",
        "handoff:manage",
        "feedback:write",
    },
    "agent": {
        "chat:send",
        "session:read:own",
        "session:manage:own",
        "handoff:manage",
        "feedback:write",
    },
    "viewer": {
        "session:read:own",
    },
}


def list_roles() -> list[str]:
    return sorted(ROLE_PERMISSIONS.keys())


def get_permissions_for_role(role: str) -> set[str]:
    return ROLE_PERMISSIONS.get(role, set()).copy()


def resolve_user_permissions(role: str, custom_permissions: list[str] | None = None) -> set[str]:
    permissions = get_permissions_for_role(role)
    if custom_permissions:
        permissions.update(custom_permissions)
    return permissions
