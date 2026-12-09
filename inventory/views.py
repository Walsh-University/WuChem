from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Chemical, Container, StorageLocation


def _chemical_search(query):
    return (
        Chemical.objects.filter(
            Q(name__icontains=query)
            | Q(cas_number__icontains=query)
            | Q(formula__icontains=query)
            | Q(synonyms__name__icontains=query)
            | Q(products__product_name__icontains=query)
            | Q(products__manufacturer__icontains=query)
            | Q(products__catalog_number__icontains=query)
        )
        .distinct()
        .prefetch_related("synonyms", "products__safety_data_sheets", "safety_data_sheets__product", "locations")
    )


@login_required
def search(request):
    query = (request.GET.get("q") or "").strip()
    chemicals = _chemical_search(query) if query else Chemical.objects.none()
    return render(request, "inventory/search.html", {"q": query, "chemicals": chemicals})


@login_required
def chemical_detail(request, pk):
    chemical = get_object_or_404(
        Chemical.objects.prefetch_related(
            "synonyms", "products__safety_data_sheets", "safety_data_sheets__product", "locations"
        ),
        pk=pk,
    )
    return render(request, "inventory/chemical_detail.html", {"chemical": chemical})


@login_required
def container_detail(request, inventory_id):
    container = get_object_or_404(Container.objects.select_related("product__chemical"), inventory_id=inventory_id)
    return render(
        request,
        "inventory/container_detail.html",
        {"container": container, "product": container.product, "chemical": container.product.chemical},
    )


@login_required
def location_detail(request, pk):
    location = get_object_or_404(StorageLocation, pk=pk)
    return render(request, "inventory/location_detail.html", {"location": location})
