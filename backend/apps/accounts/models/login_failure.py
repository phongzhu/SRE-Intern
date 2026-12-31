from django.db import models


class LoginFailure(models.Model):
    """A recent failed sign-in, kept only long enough to limit password guessing."""

    # A keyed hash, because people sometimes paste a password into the username box.
    account_key = models.CharField(max_length=64)
    address = models.GenericIPAddressField(null=True)
    created_at = models.DateTimeField(db_index=True)

    class Meta:
        indexes = [models.Index(fields=('account_key', 'created_at'))]
