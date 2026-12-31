"""Accounts role, record ownership and assignment checks."""


def can_manage_account(actor, account):
    """Only a superuser may change a superuser's account."""
    return actor.is_superuser or not account.is_superuser
