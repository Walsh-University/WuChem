import segno
from django.conf import settings
from django.contrib import admin
from django.contrib.admin.options import ActionLocation
from django.template.response import TemplateResponse

from .models import (
    Chemical,
    ChemicalLocation,
    ChemicalSynonym,
    Container,
    ContainerMovement,
    ManufacturerProduct,
    SafetyDataSheet,
    StorageLocation,
)


class ManufacturerProductInline(admin.TabularInline):
    model = ManufacturerProduct
    extra = 0


class SafetyDataSheetInline(admin.TabularInline):
    model = SafetyDataSheet
    extra = 0


class ChemicalLocationInline(admin.TabularInline):
    model = ChemicalLocation
    extra = 0


@admin.action(description="Print labels", permissions=["view"])
def print_labels(modeladmin, request, queryset):
    labels = []
    for record in queryset:
        path = record.get_absolute_url()
        url = (
            f"{settings.DJANGO_PUBLIC_URL.rstrip('/')}{path}"
            if settings.DJANGO_PUBLIC_URL
            else request.build_absolute_uri(path)
        )
        qr = segno.make_qr(url, error="m")
        labels.append({"identifier": str(record), "qr_image": qr.svg_data_uri(scale=4, light="white")})

    return TemplateResponse(
        request,
        "admin/inventory/print_labels.html",
        {
            "labels": labels,
            "back_url": request.get_full_path(),
            "back_label": "Back to list",
            "label_type": modeladmin.model._meta.verbose_name,
        },
    )


@admin.action(description="Print label", permissions=["view"], location=ActionLocation.CHANGE_FORM)
def print_container_label(modeladmin, request, queryset):
    response = print_labels(modeladmin, request, queryset)
    response.context_data["back_label"] = "Back to container"
    return response


class PrintableInventoryAdmin(admin.ModelAdmin):
    actions = (print_labels,)
    change_list_template = "admin/inventory/printable_change_list.html"


@admin.register(Chemical)
class ChemicalAdmin(admin.ModelAdmin):
    list_display = ("name", "cas_number", "formula", "flinn_classification")
    search_fields = ("name", "cas_number", "formula", "synonyms__name", "products__product_name")
    inlines = (ManufacturerProductInline, SafetyDataSheetInline, ChemicalLocationInline)
    filter_horizontal = ("synonyms",)


@admin.register(ChemicalSynonym)
class ChemicalSynonymAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(StorageLocation)
class StorageLocationAdmin(admin.ModelAdmin):
    list_display = ("name", "barcode", "kind", "parent", "building", "room")
    list_filter = ("kind",)
    search_fields = ("name", "barcode", "building", "room", "details", "parent__name")
    actions = (print_labels,)
    change_list_template = "admin/inventory/printable_change_list.html"


@admin.register(Container)
class ContainerAdmin(PrintableInventoryAdmin):
    actions = (*PrintableInventoryAdmin.actions, print_container_label)
    list_display = ("inventory_id", "barcode", "product", "chemical", "assigned_location", "current_location")
    list_select_related = ("product__chemical", "chemical", "assigned_location", "current_location")
    search_fields = (
        "inventory_id",
        "barcode",
        "chemical__name",
        "product__chemical__name",
        "product__catalog_number",
        "assigned_location__name",
        "current_location__name",
    )
    autocomplete_fields = ("chemical", "assigned_location", "current_location")
    readonly_fields = ("inventory_id",)


@admin.register(ContainerMovement)
class ContainerMovementAdmin(admin.ModelAdmin):
    list_display = ("container", "previous_location", "new_location", "user", "moved_at")
    list_select_related = ("container", "previous_location", "new_location", "user")
    search_fields = (
        "container__barcode",
        "container__chemical__name",
        "container__product__chemical__name",
        "user__username",
    )
    list_filter = ("moved_at",)
    readonly_fields = ("container", "previous_location", "new_location", "user", "moved_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
