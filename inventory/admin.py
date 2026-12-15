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


@admin.register(Container)
class ContainerAdmin(admin.ModelAdmin):
    list_display = ("id", "barcode", "chemical", "assigned_location", "current_location")
    list_select_related = ("chemical", "assigned_location", "current_location")
    search_fields = (
        "barcode",
        "chemical__name",
        "assigned_location__name",
        "current_location__name",
    )
    autocomplete_fields = ("chemical", "assigned_location", "current_location")


@admin.register(ContainerMovement)
class ContainerMovementAdmin(admin.ModelAdmin):
    list_display = ("container", "previous_location", "new_location", "user", "moved_at")
    list_select_related = ("container", "previous_location", "new_location", "user")
    search_fields = ("container__barcode", "container__chemical__name", "user__username")
    list_filter = ("moved_at",)
    readonly_fields = ("container", "previous_location", "new_location", "user", "moved_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
