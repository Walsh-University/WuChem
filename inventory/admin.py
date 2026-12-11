from django.contrib import admin

from .models import (
    Chemical,
    ChemicalLocation,
    ChemicalSynonym,
    Container,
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
    list_display = ("name", "kind", "parent", "building", "room")
    list_filter = ("kind",)
    search_fields = ("name", "building", "room", "details", "parent__name")


@admin.register(Container)
class ContainerAdmin(admin.ModelAdmin):
    list_display = ("id", "chemical", "assigned_location", "current_location")
    list_select_related = ("chemical", "assigned_location", "current_location")
    search_fields = (
        "chemical__name",
        "assigned_location__name",
        "current_location__name",
    )
    autocomplete_fields = ("chemical", "assigned_location", "current_location")
