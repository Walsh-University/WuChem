from datetime import date
from uuid import uuid4

import pytest
import segno
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils.crypto import get_random_string

from inventory.models import (
    Chemical,
    ChemicalSynonym,
    Container,
    ContainerMovement,
    ManufacturerProduct,
    SafetyDataSheet,
    StorageLocation,
)

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("model", [Container, StorageLocation])
@pytest.mark.parametrize("label_count", [1, 2])
def test_admin_prints_labels_for_selected_records(
    client, django_user_model, chemical_record, settings, model, label_count
):
    client.force_login(django_user_model.objects.create_user(username="inventory-admin", role="admin"))
    settings.DJANGO_PUBLIC_URL = "https://inventory.example.org/" if label_count == 2 else ""
    if model is Container:
        product = ManufacturerProduct.objects.create(chemical=chemical_record, manufacturer="Acme Chemicals")
        records = [Container.objects.create(product=product) for _ in range(label_count + 1)]
    else:
        records = [StorageLocation.objects.create(name=f"Cabinet {number}") for number in range(label_count + 1)]

    changelist = reverse(f"admin:inventory_{model._meta.model_name}_changelist")
    page = client.get(changelist)
    assert b'<button type="submit" class="button" name="index" value="0"' in page.content
    assert b".value = 'print_labels'" in page.content
    response = client.post(
        changelist, {"action": "print_labels", "index": "0", "_selected_action": [record.pk for record in records[:-1]]}
    )

    assert response.status_code == 200
    labels = {label["identifier"]: label["qr_image"] for label in response.context["labels"]}
    assert set(labels) == {str(record) for record in records[:-1]}
    origin = settings.DJANGO_PUBLIC_URL.rstrip("/") or "http://testserver"
    for record in records[:-1]:
        path = record.get_absolute_url()
        expected = segno.make_qr(f"{origin}{path}", error="m").svg_data_uri(scale=4, light="white")
        assert labels[str(record)] == expected
        assert expected in response.content.decode()
        assert client.get(path).status_code == 200


def test_faculty_cannot_print_location_labels(client, django_user_model):
    client.force_login(django_user_model.objects.create_user(username="faculty", role="faculty"))
    location = StorageLocation.objects.create(name="Cabinet A")
    response = client.post(
        reverse("admin:inventory_storagelocation_changelist"),
        {"action": "print_labels", "_selected_action": [location.pk]},
    )

    assert response.status_code == 302
    assert response.url.startswith(reverse("admin:login"))


def test_container_edit_prints_the_saved_label_without_saving_changes(admin_client, chemical_record):
    original = ManufacturerProduct.objects.create(chemical=chemical_record, manufacturer="Acme Chemicals")
    replacement = ManufacturerProduct.objects.create(chemical=chemical_record, manufacturer="Example Labs")
    container = Container.objects.create(product=original)
    change_url = reverse("admin:inventory_container_change", args=[container.pk])

    page = admin_client.get(change_url)
    submit_row = page.content.decode().split('<div class="submit-row">', 1)[1].split("</div>", 1)[0]
    for button in ("_save", "_addanother", "_continue", "CHANGE_FORM-action"):
        assert f'name="{button}"' in submit_row
    assert b'value="print_container_label"' not in admin_client.get(reverse("admin:inventory_container_add")).content

    response = admin_client.post(
        change_url,
        {"CHANGE_FORM-action": "print_container_label", "_selected_action": container.pk, "product": replacement.pk},
    )

    assert response.status_code == 200
    assert [label["identifier"] for label in response.context["labels"]] == [str(container.inventory_id)]
    assert response.context["back_url"] == change_url
    container.refresh_from_db()
    assert container.product == original


def test_location_label_url_requires_login_and_survives_rename(client, django_user_model):
    location = StorageLocation.objects.create(name="Cabinet A")
    path = location.get_absolute_url()
    assert client.get(path).status_code == 302

    location.name = "Cabinet B"
    location.save(update_fields=["name"])
    assert location.get_absolute_url() == path
    client.force_login(django_user_model.objects.create_user(username="location-reader"))
    assert b"Cabinet B" in client.get(path).content


@pytest.fixture
def signed_in_client(client, django_user_model):
    user = django_user_model.objects.create_user(username="lab-user")
    client.force_login(user)
    return client


@pytest.fixture
def chemical_record():
    chemical = Chemical.objects.create(
        name="Acetone",
        cas_number="67-64-1",
        formula="C3H6O",
        flinn_classification="Flammable Liquid",
        storage_instructions="Store in a flammable liquids cabinet.",
    )
    synonym = ChemicalSynonym.objects.create(name="2-propanone")
    chemical.synonyms.add(synonym)
    return chemical


def test_chemical_search_requires_login(client):
    response = client.get(reverse("chem_core:search"), {"q": "acetone"})

    assert response.status_code == 302


@pytest.mark.parametrize(
    "query",
    ["acet", "2-prop", "67-64", "C3H", "ACME-42"],
)
def test_search_matches_partial_identifiers_and_product_details(signed_in_client, chemical_record, query):
    ManufacturerProduct.objects.create(
        chemical=chemical_record,
        manufacturer="Acme Chemicals",
        product_name="Acetone solvent",
        catalog_number="ACME-42",
    )

    response = signed_in_client.get(reverse("chem_core:search"), {"q": query})

    assert response.status_code == 200
    assert list(response.context["chemicals"]) == [chemical_record]


def test_search_returns_a_chemical_once_when_multiple_products_match(signed_in_client, chemical_record):
    ManufacturerProduct.objects.create(
        chemical=chemical_record,
        manufacturer="Acme Chemicals",
        product_name="Acetone",
        catalog_number="ACME-1",
    )
    ManufacturerProduct.objects.create(
        chemical=chemical_record,
        manufacturer="Example Labs",
        product_name="Acetone reagent",
        catalog_number="EX-2",
    )

    response = signed_in_client.get(reverse("chem_core:search"), {"q": "acet"})

    assert response.status_code == 200
    assert list(response.context["chemicals"]) == [chemical_record]
    assert response.content.decode().count('class="card"') == 1


def test_search_results_link_to_sds_and_show_storage_and_location(signed_in_client, chemical_record):
    SafetyDataSheet.objects.create(
        chemical=chemical_record,
        title="Acetone SDS",
        url="https://example.com/acetone-sds.pdf",
        revision_date=date(2026, 1, 15),
    )
    location = StorageLocation.objects.create(
        name="Flammables cabinet 2",
        building="Science Hall",
        room="101",
        details="Lower shelf",
    )
    location.chemicals.add(chemical_record)

    response = signed_in_client.get(reverse("chem_core:search"), {"q": "acetone"})
    detail_response = signed_in_client.get(reverse("inventory:chemical_detail", args=[chemical_record.pk]))

    assert response.status_code == 200
    assert reverse("inventory:chemical_detail", args=[chemical_record.pk]) in response.content.decode()
    assert "https://example.com/acetone-sds.pdf" in response.content.decode()
    assert "Store in a flammable liquids cabinet." in response.content.decode()
    assert "Flinn classification:</strong> Flammable Liquid" in response.content.decode()
    assert "Flammables cabinet 2" in response.content.decode()
    assert "Lower shelf" in response.content.decode()

    assert detail_response.status_code == 200
    assert "Acetone SDS" in detail_response.content.decode()
    assert 'Flinn classification</dt><dd class="col-sm-9">Flammable Liquid' in detail_response.content.decode()
    assert "Science Hall" in detail_response.content.decode()


def test_search_and_detail_show_product_specific_sds(signed_in_client, chemical_record):
    product = ManufacturerProduct.objects.create(
        chemical=chemical_record,
        manufacturer="Acme Chemicals",
        product_name="Anhydrous Acetone",
        catalog_number="ACME-42",
    )
    SafetyDataSheet.objects.create(
        chemical=chemical_record,
        product=product,
        title="Acme Anhydrous Acetone SDS",
        url="https://example.com/acme-42-sds.pdf",
    )

    search_response = signed_in_client.get(reverse("chem_core:search"), {"q": "ACME-42"})
    detail_response = signed_in_client.get(reverse("inventory:chemical_detail", args=[chemical_record.pk]))

    assert "https://example.com/acme-42-sds.pdf" in search_response.content.decode()
    assert "Acme Chemicals Anhydrous Acetone" in search_response.content.decode()
    assert "https://example.com/acme-42-sds.pdf" in detail_response.content.decode()
    assert "Acme Chemicals Anhydrous Acetone: Acme Anhydrous Acetone SDS" in detail_response.content.decode()


def test_search_and_detail_distinguish_general_and_multiple_product_sds(signed_in_client, chemical_record):
    acme_product = ManufacturerProduct.objects.create(
        chemical=chemical_record,
        manufacturer="Acme Chemicals",
        product_name="Anhydrous Acetone",
        catalog_number="ACME-42",
    )
    example_product = ManufacturerProduct.objects.create(
        chemical=chemical_record,
        manufacturer="Example Labs",
        product_name="Acetone Solution",
        catalog_number="EX-17",
    )
    SafetyDataSheet.objects.create(
        chemical=chemical_record,
        title="General Acetone SDS",
        url="https://example.com/acetone-general.pdf",
    )
    SafetyDataSheet.objects.create(
        chemical=chemical_record,
        product=acme_product,
        title="Acme SDS",
        url="https://example.com/acme.pdf",
    )
    SafetyDataSheet.objects.create(
        chemical=chemical_record,
        product=example_product,
        title="Example Labs SDS",
        url="https://example.com/example-labs.pdf",
    )

    search_response = signed_in_client.get(reverse("chem_core:search"), {"q": "acetone"})
    detail_response = signed_in_client.get(reverse("inventory:chemical_detail", args=[chemical_record.pk]))

    for response in (search_response, detail_response):
        content = response.content.decode()
        assert "https://example.com/acetone-general.pdf" in content
        assert "https://example.com/acme.pdf" in content
        assert "https://example.com/example-labs.pdf" in content
        assert "Acme Chemicals Anhydrous Acetone: Acme SDS" in content
        assert "Example Labs Acetone Solution: Example Labs SDS" in content


def test_chemical_detail_shows_empty_sds_state(signed_in_client, chemical_record):
    response = signed_in_client.get(reverse("inventory:chemical_detail", args=[chemical_record.pk]))

    assert response.status_code == 200
    assert "No safety data sheet is linked yet." in response.content.decode()


def test_sds_product_must_belong_to_its_chemical(chemical_record):
    other_chemical = Chemical.objects.create(name="Ethanol")
    product = ManufacturerProduct.objects.create(
        chemical=other_chemical,
        manufacturer="Example Labs",
        catalog_number="ETH-1",
    )
    with pytest.raises(ValidationError, match="associated with this chemical"):
        SafetyDataSheet.objects.create(
            chemical=chemical_record,
            product=product,
            title="Mismatched SDS",
            url="https://example.com/mismatched-sds.pdf",
        )


@pytest.fixture
def container_record(chemical_record):
    product = ManufacturerProduct.objects.create(
        chemical=chemical_record,
        manufacturer="Acme Chemicals",
        catalog_number="ACME-42",
    )
    return Container.objects.create(product=product)


@pytest.mark.parametrize(
    ("route_name", "workflow"),
    [("inventory:move_container", "move"), ("inventory:return_container", "return")],
)
def test_container_location_workflow_scans_qr_labels_and_records_the_confirmed_move(
    signed_in_client, container_record, route_name, workflow
):
    previous = StorageLocation.objects.create(name="Stock cabinet", barcode="STOCK-1")
    destination = StorageLocation.objects.create(name="Working bench", barcode="BENCH-1")
    container_record.current_location = previous
    container_record.save(update_fields=["current_location"])
    move_url = reverse(route_name)

    start = signed_in_client.get(move_url)
    assert start.context["workflow"] == workflow
    scan_container = signed_in_client.post(
        move_url,
        {"action": "scan_container", "barcode": f"https://wuchem.example{container_record.get_absolute_url()}"},
    )
    destination_scan = signed_in_client.get(move_url)
    scan_destination = signed_in_client.post(
        move_url,
        {"action": "scan_destination", "barcode": f"https://wuchem.example{destination.get_absolute_url()}"},
    )
    confirmation = signed_in_client.get(move_url)
    complete = signed_in_client.post(move_url, {"action": "confirm"})

    assert start.context["step"] == "container"
    assert scan_container.status_code == 302
    assert scan_container.url == move_url
    assert destination_scan.context["step"] == "destination"
    assert scan_destination.status_code == 302
    assert scan_destination.url == move_url
    assert confirmation.context["step"] == "confirm"
    assert confirmation.context["workflow"] == workflow
    assert complete.context["step"] == "complete"
    assert complete.context["workflow"] == workflow
    if workflow == "return":
        assert "Return recorded." in complete.content.decode()

    container_record.refresh_from_db()
    movement = ContainerMovement.objects.get(container=container_record)
    assert container_record.current_location == destination
    assert movement.previous_location == previous
    assert movement.new_location == destination
    assert movement.user_id == int(signed_in_client.session["_auth_user_id"])
    assert movement.moved_at is not None


def test_move_container_reports_unknown_barcodes_and_can_start_over(signed_in_client, container_record):
    move_url = reverse("inventory:move_container")
    unknown_container = signed_in_client.post(
        move_url,
        {"action": "scan_container", "barcode": "UNKNOWN"},
    )
    assert "No container matches that barcode." in unknown_container.content.decode()

    signed_in_client.post(move_url, {"action": "scan_container", "barcode": str(container_record.inventory_id)})
    unknown_destination = signed_in_client.post(
        move_url,
        {"action": "scan_destination", "barcode": "UNKNOWN"},
    )
    assert "No destination matches that barcode." in unknown_destination.content.decode()

    start_over = signed_in_client.post(move_url, {"action": "start_over"})

    assert start_over.status_code == 302
    assert start_over.url == move_url
    assert "inventory_container_move" not in signed_in_client.session


def test_container_links_identify_each_bottle_and_its_chemical(signed_in_client, container_record, chemical_record):
    another_container = Container.objects.create(product=container_record.product)
    chemical_url = reverse("inventory:chemical_detail", args=[chemical_record.pk])

    assert container_record.get_absolute_url() != another_container.get_absolute_url()
    for container in (container_record, another_container):
        response = signed_in_client.get(container.get_absolute_url())

        assert response.status_code == 200
        assert response.context["container"] == container
        assert str(container.inventory_id) in response.content.decode()
        assert f'href="{chemical_url}"' in response.content.decode()


def test_duplicate_container_inventory_id_is_rejected(container_record):
    with pytest.raises(IntegrityError), transaction.atomic():
        Container.objects.create(product=container_record.product, inventory_id=container_record.inventory_id)


def test_container_link_returns_to_record_after_login(client, django_user_model, container_record):
    password = get_random_string(32)
    django_user_model.objects.create_user(username="lab-user", password=password)
    container_url = container_record.get_absolute_url()

    response = client.get(container_url, follow=True)

    assert response.context["next"] == container_url
    response = client.post(
        reverse("login"),
        {"username": "lab-user", "password": password, "next": response.context["next"]},
        follow=True,
    )
    assert response.redirect_chain == [(container_url, 302)]
    assert response.context["container"] == container_record


def test_unknown_container_link_returns_404(signed_in_client):
    response = signed_in_client.get(reverse("inventory:container_detail", args=[uuid4()]))

    assert response.status_code == 404
