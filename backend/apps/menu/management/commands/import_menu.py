import json

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.menu.models import Category, ItemSize, MenuItem


class Command(BaseCommand):
    """
    Import (or update) menu categories/items/sizes from a JSON file.

    Usage:
        python manage.py import_menu path/to/menu.json
        python manage.py import_menu path/to/menu.json --dry-run
    """

    help = "وارد کردن دسته‌بندی‌ها و آیتم‌های منو از یک فایل JSON به دیتابیس"

    def add_arguments(self, parser):
        parser.add_argument(
            "json_file",
            type=str,
            help="مسیر فایل JSON منو (مثلاً coffee_shop_menu.json)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="فقط نتیجه رو نشون بده، هیچی رو واقعا تو دیتابیس ذخیره نکن",
        )

    def handle(self, *args, **options):
        path = options["json_file"]
        dry_run = options["dry_run"]

        data = self._load_json(path)

        stats = {
            "cat_created": 0, "cat_updated": 0,
            "item_created": 0, "item_updated": 0,
            "size_created": 0, "size_updated": 0,
            "item_skipped": 0,
        }

        with transaction.atomic():
            category_map = self._import_categories(data.get("categories", []), stats)
            self._import_items(data.get("items", []), category_map, stats)

            if dry_run:
                self.stdout.write(self.style.WARNING(
                    "\n[dry-run] هیچ تغییری ذخیره نشد (rollback انجام شد)."
                ))
                transaction.set_rollback(True)

        self._print_summary(stats, dry_run)

    # ---- helpers -----------------------------------------------------

    def _load_json(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            raise CommandError(f"فایل پیدا نشد: {path}")
        except json.JSONDecodeError as exc:
            raise CommandError(f"فایل JSON معتبر نیست: {exc}")

    def _import_categories(self, categories_data, stats):
        category_map = {}
        for cat in categories_data:
            name = cat["name"]
            obj, created = Category.objects.update_or_create(
                name=name,
                defaults={
                    "display_order": cat.get("display_order", 0),
                    "is_visible": cat.get("is_visible", True),
                },
            )
            category_map[name] = obj
            if created:
                stats["cat_created"] += 1
                self.stdout.write(self.style.SUCCESS(f"+ دسته جدید: {name}"))
            else:
                stats["cat_updated"] += 1
                self.stdout.write(f"~ دسته آپدیت شد: {name}")
        return category_map

    def _import_items(self, items_data, category_map, stats):
        for item in items_data:
            cat_name = item.get("category")
            category = category_map.get(cat_name) or Category.objects.filter(name=cat_name).first()

            if category is None:
                stats["item_skipped"] += 1
                self.stdout.write(self.style.WARNING(
                    f"! دسته‌ی '{cat_name}' پیدا نشد -> آیتم '{item.get('name')}' رد شد."
                ))
                continue

            sizes_data = item.get("sizes", [])
            # base_price طبق قانون مدل باید برابر ارزون‌ترین سایز باشه.
            base_price = min((s["price"] for s in sizes_data), default=item.get("base_price", 0))

            menu_item, created = MenuItem.objects.update_or_create(
                name=item["name"],
                category=category,
                defaults={
                    "description": item.get("description", ""),
                    "base_price": base_price,
                    "is_available": item.get("is_available", True),
                    "is_visible": item.get("is_visible", True),
                },
            )
            if created:
                stats["item_created"] += 1
                self.stdout.write(self.style.SUCCESS(f"  + آیتم جدید: {menu_item.name}"))
            else:
                stats["item_updated"] += 1
                self.stdout.write(f"  ~ آیتم آپدیت شد: {menu_item.name}")

            self._import_sizes(sizes_data, menu_item, stats)

    def _import_sizes(self, sizes_data, menu_item, stats):
        for size in sizes_data:
            _, created = ItemSize.objects.update_or_create(
                item=menu_item,
                name=size["name"],
                defaults={
                    "price": size["price"],
                    "is_available": size.get("is_available", True),
                    "display_order": size.get("display_order", 0),
                },
            )
            if created:
                stats["size_created"] += 1
            else:
                stats["size_updated"] += 1

    def _print_summary(self, stats, dry_run):
        title = "خلاصه (dry-run)" if dry_run else "خلاصه"
        self.stdout.write(self.style.SUCCESS(
            f"\n{title}:\n"
            f"  دسته‌ها : {stats['cat_created']} جدید / {stats['cat_updated']} آپدیت\n"
            f"  آیتم‌ها : {stats['item_created']} جدید / {stats['item_updated']} آپدیت"
            f" / {stats['item_skipped']} رد شده\n"
            f"  سایزها  : {stats['size_created']} جدید / {stats['size_updated']} آپدیت\n"
        ))
