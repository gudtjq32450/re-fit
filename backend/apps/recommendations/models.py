from django.conf import settings
from django.db import models


class Session(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recommendation_sessions",
    )
    step = models.PositiveSmallIntegerField(default=1)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "rec_sessions"


class Choice(models.Model):
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="choices")
    step = models.PositiveSmallIntegerField()
    offered_ids = models.JSONField(default=list)
    selected_item = models.ForeignKey(
        "catalog.Item",
        on_delete=models.PROTECT,
        related_name="selected_choices",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "rec_choices"
        constraints = [
            models.UniqueConstraint(
                fields=["session", "step"],
                name="uniq_rec_choice_session_step",
            )
        ]


class Retrieval(models.Model):
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="retrievals")
    item_ids = models.JSONField(default=list)
    scores = models.JSONField(default=list)
    model_version = models.CharField(max_length=40, default="keyword-v1")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "rec_retrievals"
