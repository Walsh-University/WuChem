import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse


class Chemical(models.Model):
    name = models.CharField(max_length=255, unique=True)
    cas_number = models.CharField(max_length=32, blank=True, db_index=True)
    formula = models.CharField(max_length=128, blank=True, db_index=True)
    flinn_classification = models.CharField(max_length=255, blank=True)
    storage_instructions = models.TextField(blank=True)
    synonyms = models.ManyToManyField("ChemicalSynonym", blank=True, related_name="chemicals")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ChemicalSynonym(models.Model):
    name = models.CharField(max_length=255, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "chemical synonyms"

    def __str__(self):
        return self.name


class ManufacturerProduct(models.Model):
    chemical = models.ForeignKey(Chemical, on_delete=models.CASCADE, related_name="products")
    manufacturer = models.CharField(max_length=255)
    product_name = models.CharField(max_length=255, blank=True)
    catalog_number = models.CharField(max_length=128, blank=True)

    class Meta:
        ordering = ["manufacturer", "product_name", "catalog_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["chemical", "manufacturer", "catalog_number"],
                name="unique_chemical_manufacturer_catalog",
            ),
        ]

    def __str__(self):
        label = self.product_name or self.chemical.name
        return f"{self.manufacturer} {label}".strip()


class SafetyDataSheet(models.Model):
    chemical = models.ForeignKey(Chemical, on_delete=models.CASCADE, related_name="safety_data_sheets")
    product = models.ForeignKey(
        "ManufacturerProduct",
        on_delete=models.CASCADE,
        related_name="safety_data_sheets",
        null=True,
        blank=True,
        help_text="Leave blank for a sheet that applies to the chemical generally.",
    )
    title = models.CharField(max_length=255, blank=True)
    url = models.URLField(max_length=1000)
    revision_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-revision_date", "title"]

    def __str__(self):
        return self.title or f"SDS for {self.chemical.name}"

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.product_id and self.chemical_id and self.product.chemical_id != self.chemical_id:
            raise ValidationError({"product": "Select a product associated with this chemical."})


class StorageLocation(models.Model):
    class Kind(models.TextChoices):
        BUILDING = "building", "Building"
        ROOM = "room", "Room"
        CABINET = "cabinet", "Cabinet"
        SHELF = "shelf", "Shelf"
        LABORATORY = "laboratory", "Laboratory"
        HOOD = "hood", "Hood"
        BENCH = "bench", "Bench"
        WORK_AREA = "work_area", "Designated work area"
        OTHER = "other", "Other / unspecified"

    name = models.CharField(max_length=255, unique=True)
    barcode = models.CharField(max_length=128, unique=True, null=True, blank=True)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.OTHER)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )
    building = models.CharField(max_length=128, blank=True)
    room = models.CharField(max_length=128, blank=True)
    details = models.CharField(max_length=255, blank=True)
    chemicals = models.ManyToManyField(Chemical, through="ChemicalLocation", related_name="locations")

    class Meta:
        ordering = ["building", "room", "name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("inventory:location_detail", kwargs={"pk": self.pk})


class Container(models.Model):
    inventory_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    product = models.ForeignKey(
        ManufacturerProduct,
        on_delete=models.PROTECT,
        related_name="containers",
        null=True,
        blank=True,
    )
    chemical = models.ForeignKey(
        Chemical,
        on_delete=models.CASCADE,
        related_name="containers",
        null=True,
        blank=True,
    )
    barcode = models.CharField(max_length=128, unique=True, null=True, blank=True)
    assigned_location = models.ForeignKey(
        StorageLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_containers",
    )
    current_location = models.ForeignKey(
        StorageLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="current_containers",
    )

    class Meta:
        ordering = ["inventory_id"]

    def __str__(self):
        return str(self.inventory_id)

    def get_absolute_url(self):
        return reverse("inventory:container_detail", kwargs={"inventory_id": self.inventory_id})

    @property
    def display_chemical(self):
        if self.product_id:
            return self.product.chemical
        return self.chemical

    def clean(self):
        super().clean()
        if not self.product_id and not self.chemical_id:
            raise ValidationError("Select a chemical or a manufacturer product for this container.")
        if self.product_id and self.chemical_id and self.product.chemical_id != self.chemical_id:
            raise ValidationError({"product": "Select a product associated with this chemical."})


class ContainerMovement(models.Model):
    container = models.ForeignKey(Container, on_delete=models.PROTECT, related_name="movements")
    previous_location = models.ForeignKey(
        StorageLocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="departed_container_movements",
    )
    new_location = models.ForeignKey(
        StorageLocation,
        on_delete=models.PROTECT,
        related_name="arrived_container_movements",
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="container_movements")
    moved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-moved_at", "-pk"]

    def __str__(self):
        return f"{self.container} moved to {self.new_location} at {self.moved_at}"


class ChemicalLocation(models.Model):
    chemical = models.ForeignKey(Chemical, on_delete=models.CASCADE)
    location = models.ForeignKey(StorageLocation, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["chemical", "location"], name="unique_chemical_location"),
        ]

    def __str__(self):
        return f"{self.chemical} at {self.location}"
