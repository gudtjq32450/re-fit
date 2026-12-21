from django.db import models


class Category(models.Model):
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
    )
    name = models.CharField(max_length=80)

    class Meta:
        db_table = "catalog_categories"
        unique_together = ("parent", "name")

    def __str__(self):
        return self.name


class StyleTag(models.Model):
    name = models.CharField(max_length=60, unique=True)

    class Meta:
        db_table = "catalog_style_tags"

    def __str__(self):
        return self.name


class Item(models.Model):
    source = models.CharField(max_length=40, default="seed")
    external_id = models.CharField(max_length=80)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="items",
    )
    name = models.CharField(max_length=200)
    image = models.CharField(max_length=500, blank=True, default="")
    rights = models.JSONField(default=dict)
    attributes = models.JSONField(default=dict)
    embedding = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = "catalog_items"
        constraints = [
            models.UniqueConstraint(
                fields=["source", "external_id"],
                name="uniq_catalog_item_source_external",
            )
        ]

    def __str__(self):
        return f"[{self.source}:{self.external_id}] {self.name}"


class ItemTag(models.Model):
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="item_tags")
    tag = models.ForeignKey(StyleTag, on_delete=models.CASCADE, related_name="item_tags")

    class Meta:
        db_table = "catalog_item_tags"
        unique_together = ("item", "tag")
