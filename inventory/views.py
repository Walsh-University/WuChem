from urllib.parse import urlsplit
from uuid import UUID

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from .models import Chemical, Container, ContainerMovement, StorageLocation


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


def _scan_value(value, resource):
    value = value.strip()
    parts = [part for part in urlsplit(value).path.split("/") if part]
    try:
        marker_index = parts.index(resource)
    except ValueError:
        return value, False
    if marker_index + 1 < len(parts):
        return parts[marker_index + 1], True
    return value, False


def _container_location_workflow(request, workflow):
    session_key = f"inventory_container_{workflow}"
    workflow_url = f"inventory:{workflow}_container"
    state = request.session.get(session_key, {})
    error = ""

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "scan_container":
            request.session.pop(session_key, None)
            state = {}
            barcode, _ = _scan_value(request.POST.get("barcode", ""), "containers")
            containers = Container.objects.select_related("chemical", "product__chemical")
            container = containers.filter(barcode=barcode).first()
            if container is None:
                try:
                    container = containers.filter(inventory_id=UUID(barcode)).first()
                except ValueError:
                    pass
            if not container:
                error = "No container matches that barcode. Try scanning it again."
            else:
                state = {"step": "destination", "container_id": container.pk}
                request.session[session_key] = state
                return redirect(workflow_url)

        elif action == "scan_destination" and state.get("step") == "destination":
            barcode, is_url = _scan_value(request.POST.get("barcode", ""), "locations")
            destination = StorageLocation.objects.filter(barcode=barcode).first()
            if destination is None and is_url:
                try:
                    destination = StorageLocation.objects.filter(pk=int(barcode)).first()
                except ValueError:
                    pass
            if not destination:
                error = "No destination matches that barcode. Try scanning it again."
            else:
                state["step"] = "confirm"
                state["destination_id"] = destination.pk
                request.session[session_key] = state
                return redirect(workflow_url)

        elif action == "confirm" and state.get("step") == "confirm":
            try:
                with transaction.atomic():
                    container = (
                        Container.objects.select_for_update()
                        .select_related("chemical", "product__chemical", "current_location")
                        .get(pk=state["container_id"])
                    )
                    destination = StorageLocation.objects.get(pk=state["destination_id"])
                    ContainerMovement.objects.create(
                        container=container,
                        previous_location=container.current_location,
                        new_location=destination,
                        user=request.user,
                    )
                    container.current_location = destination
                    container.save(update_fields=["current_location"])
            except Container.DoesNotExist, StorageLocation.DoesNotExist, KeyError:
                error = "The container or destination is no longer available. Start the scan again."
                request.session.pop(session_key, None)
                state = {}
            else:
                request.session.pop(session_key, None)
                return render(
                    request,
                    "inventory/move_container.html",
                    {
                        "step": "complete",
                        "workflow": workflow,
                        "container": container,
                        "destination": destination,
                    },
                )

        elif action == "start_over":
            request.session.pop(session_key, None)
            return redirect(workflow_url)

    step = state.get("step", "container")
    container = None
    destination = None
    if step in {"destination", "confirm"}:
        container = (
            Container.objects.filter(pk=state.get("container_id"))
            .select_related("chemical", "current_location")
            .first()
        )
        if not container:
            request.session.pop(session_key, None)
            step = "container"
            error = error or "The scanned container is no longer available. Start again."
    if step == "confirm":
        destination = StorageLocation.objects.filter(pk=state.get("destination_id")).first()
        if not destination:
            request.session.pop(session_key, None)
            step = "container"
            container = None
            error = error or "The scanned destination is no longer available. Start again."

    return render(
        request,
        "inventory/move_container.html",
        {"step": step, "workflow": workflow, "container": container, "destination": destination, "error": error},
    )


@login_required
def move_container(request):
    return _container_location_workflow(request, "move")


@login_required
def return_container(request):
    return _container_location_workflow(request, "return")


@login_required
def container_detail(request, inventory_id):
    container = get_object_or_404(Container.objects.select_related("product__chemical"), inventory_id=inventory_id)
    return render(
        request,
        "inventory/container_detail.html",
        {"container": container, "product": container.product, "chemical": container.display_chemical},
    )


@login_required
def location_detail(request, pk):
    location = get_object_or_404(StorageLocation, pk=pk)
    return render(request, "inventory/location_detail.html", {"location": location})
