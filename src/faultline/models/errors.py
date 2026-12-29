class RequestRefused(Exception):
    """The request breaks a rule, so trying again will not help."""


class NotAllowed(RequestRefused):
    def __init__(self) -> None:
        super().__init__("Only the company's API key can do this")


class MemberAlreadyExists(RequestRefused):
    def __init__(self, email: str) -> None:
        super().__init__(f"{email} already has access")


class MemberNotFound(RequestRefused):
    def __init__(self) -> None:
        super().__init__("No such member")


class TenantNotFound(RequestRefused):
    def __init__(self) -> None:
        super().__init__("No such company")
