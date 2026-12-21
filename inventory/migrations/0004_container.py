# This migration extends the Container created by the location and movement
# migrations. It follows them to avoid defining the model a second time.
import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("inventory", "0005_container_barcode_storagelocation_barcode_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="container",
            name="inventory_id",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
        migrations.AddField(
            model_name="container",
            name="product",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="containers",
                to="inventory.manufacturerproduct",
            ),
        ),
        migrations.AlterField(
            model_name="container",
            name="chemical",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="containers",
                to="inventory.chemical",
            ),
        ),
        migrations.AlterModelOptions(
            name="container",
            options={"ordering": ["inventory_id"]},
        ),
    ]
