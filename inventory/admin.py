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
    ManufacturerProduct,
    SafetyDataSheet,
    StorageLocation,
)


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


class ManufacturerProductInline(admin.TabularInline):
    model = ManufacturerProduct
    extra = 0


class SafetyDataSheetInline(admin.TabularInline):
    model = SafetyDataSheet
    extra = 0


class ChemicalLocationInline(admin.TabularInline):
    model = ChemicalLocation
    extra = 0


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
class StorageLocationAdmin(PrintableInventoryAdmin):
    list_display = ("name", "building", "room")
    search_fields = ("name", "building", "room", "details")


@admin.register(Container)
class ContainerAdmin(PrintableInventoryAdmin):
    actions = (*PrintableInventoryAdmin.actions, print_container_label)
    list_display = ("inventory_id", "product")
    list_select_related = ("product__chemical",)
    search_fields = ("inventory_id", "product__chemical__name", "product__catalog_number")
    readonly_fields = ("inventory_id",)
