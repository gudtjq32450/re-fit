from django.conf import settings
from django.db import models
from django.db.models import Q


class GarmentModel(models.Model):
    code = models.CharField(max_length=30, unique=True)  # tshirt, hoodie, jacket, dress, pants
    name = models.CharField(max_length=80)
    glb = models.CharField(max_length=500, blank=True, default="")
    version = models.CharField(max_length=20, default="1.0")

    class Meta:
        db_table = "studio_garment_models"

    def __str__(self):
        return f"{self.name} ({self.code})"


class Material(models.Model):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    texture = models.JSONField(default=dict)
    composition = models.CharField(max_length=120, default="미상")
    gsm_weight = models.PositiveIntegerField(default=200)

    class Meta:
        db_table = "studio_materials"

    def __str__(self):
        return self.name


class Preset(models.Model):
    model = models.ForeignKey(GarmentModel, on_delete=models.PROTECT, related_name="presets")
    material = models.ForeignKey(Material, on_delete=models.PROTECT, related_name="presets")
    allowed_sizes = models.JSONField(default=list)
    allowed_colors = models.JSONField(default=list)
    allowed_lighting = models.JSONField(default=list)
    physics = models.JSONField(default=dict)
    initial_state = models.JSONField(default=dict)
    version = models.CharField(max_length=20, default="1.0")

    class Meta:
        db_table = "studio_presets"
        constraints = [
            models.UniqueConstraint(
                fields=["model", "material", "version"],
                name="uniq_studio_preset_combo",
            )
        ]

    def __str__(self):
        return f"{self.model.code} / {self.material.code} (v{self.version})"


class Design(models.Model):
    MAX_SLOTS = 5

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="studio_designs",
    )
    slot = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=120)
    preset = models.ForeignKey(Preset, on_delete=models.PROTECT, related_name="designs")
    options = models.JSONField(default=dict)
    thumbnail = models.CharField(max_length=500, blank=True, default="")
    revision = models.PositiveIntegerField(default=1)
    source_post = models.ForeignKey(
        "community.Post",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="remixed_designs",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "studio_designs"
        ordering = ["slot"]
        constraints = [
            models.CheckConstraint(
                condition=Q(slot__gte=1) & Q(slot__lte=5),
                name="chk_studio_design_slot_1_5",
            ),
            models.UniqueConstraint(
                fields=["owner", "slot"],
                name="uniq_studio_design_owner_slot",
            ),
        ]

    def __str__(self):
        return f"{self.owner_id} [slot {self.slot}] {self.name}"


class DesignTag(models.Model):
    design = models.ForeignKey(Design, on_delete=models.CASCADE, related_name="design_tags")
    tag = models.ForeignKey("catalog.StyleTag", on_delete=models.CASCADE, related_name="design_tags")
    score = models.FloatField(default=1.0)
    version = models.CharField(max_length=20, default="1.0")

    class Meta:
        db_table = "studio_design_tags"
        unique_together = ("design", "tag")
