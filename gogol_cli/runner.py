"""Script run."""

import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import typer
from PIL import Image

from gogol_cli import constants as const
from gogol_cli.art_exhibition.docx_parser import parse_art_exhibition_file
from gogol_cli.books.docx_parser import parse_books_file
from gogol_cli.books.schemas import ParsedBookEntry
from gogol_cli.clients import DatabaseClient
from gogol_cli.events.docx_parser import _prompt_event_details, parse_event_file
from gogol_cli.events.schemas import ParsedEvent
from gogol_cli.exhibition.docx_parser import parse_exhibition_folder
from gogol_cli.exceptions import EmailConfigError, SMTPConfigError
from gogol_cli.news.docx_parser import parse_news_file
from gogol_cli.exporters import AbstractExporter, PlainExporter, SMTPExporter
from gogol_cli.exporters.smtp import EmailConfig, SMTPConfig
from gogol_cli.service import GogolCLIService, EventData
from gogol_cli.ssh_file_manager import SSHConfig, SSHFileManager
from gogol_cli.virtual_exhibition.parser import _prompt_dates, parse_virtual_exhibition_folder


async def pin_event(
    database_uri: str,
    event_urls: list[str],
    dry_run: bool,
    ssh_config: SSHConfig,
) -> None:
    """Run the script."""
    database_client = DatabaseClient(database_uri)
    ssh_file_manager = SSHFileManager(ssh_config)
    cli_service = GogolCLIService(database_client, ssh_file_manager, dry_run)

    for event_url in event_urls:
        event = await cli_service.get_event(event_url)
        await cli_service.pin_event(event)


async def copy_event(
    database_uri: str,
    event_url: str,
    new_event_date_str: str,
    new_event_time_str: str,
    new_price: str | None,
    dry_run: bool,
    ssh_config: SSHConfig,
) -> None:
    """Run the script."""
    database_client = DatabaseClient(database_uri)
    ssh_file_manager = SSHFileManager(ssh_config)
    cli_service = GogolCLIService(database_client, ssh_file_manager, dry_run)

    old_event = await cli_service.get_event(event_url)
    new_url = await cli_service.copy_event(
        old_event, new_event_date_str, new_event_time_str, new_price
    )
    typer.echo(new_url)


async def xcopy_events(
    database_uri: str,
    instructions: list[tuple[str, list[tuple[date, str]]]],
    dry_run: bool,
    ssh_config: SSHConfig,
) -> None:
    """Copy one or more events from parsed xcopy instructions."""
    database_client = DatabaseClient(database_uri)
    ssh_file_manager = SSHFileManager(ssh_config)
    cli_service = GogolCLIService(database_client, ssh_file_manager, dry_run)

    for url, date_times in instructions:
        old_event = await cli_service.get_event(url)
        for d, time_str in date_times:
            new_url = await cli_service.copy_event(
                old_event, d.strftime("%Y-%m-%d"), time_str, None
            )
            typer.echo(f"{d:%d.%m} {time_str.replace('-', ':')} — {new_url}")


async def export_statistics(
    database_uri: str,
    month_number: int,
    year_suffix: str,
    dry_run: bool,
    smtp_config: SMTPConfig | None = None,
    email_config: EmailConfig | None = None,
) -> None:
    """Run the script."""
    database_client = DatabaseClient(database_uri)
    cli_service = GogolCLIService(database_client, dry_run=dry_run)

    statistics = await cli_service.export(month_number, year_suffix)

    if dry_run:
        exporter: AbstractExporter = PlainExporter()
    else:
        if smtp_config is None:
            raise SMTPConfigError("SMTP config is not provided")
        if email_config is None:
            raise EmailConfigError("Email config is not provided")
        exporter = SMTPExporter(smtp_config, email_config)

    exporter.export(statistics)


async def copy_chronograph(
    database_uri: str,
    month_number: int,
    year_suffix: str,
    dry_run: bool,
    ssh_config: SSHConfig,
) -> None:
    """Run the script."""
    database_client = DatabaseClient(database_uri)
    ssh_file_manager = SSHFileManager(ssh_config)
    cli_service = GogolCLIService(database_client, ssh_file_manager, dry_run)

    await cli_service.copy_chronograph(month_number, year_suffix)


async def create_exhibition(
    database_uri: str,
    folder_path: str,
    active_from: datetime,
    dry_run: bool,
    ssh_config: SSHConfig,
) -> None:
    """Run the exhibition creation script."""
    parsed = parse_exhibition_folder(folder_path)

    database_client = DatabaseClient(database_uri)
    ssh_file_manager = SSHFileManager(ssh_config)
    cli_service = GogolCLIService(database_client, ssh_file_manager, dry_run)

    exhibition_url = await cli_service.create_exhibition(parsed, active_from)
    typer.echo(f"\n✓ Created exhibition {parsed.title} — {exhibition_url}")


async def create_virtual_exhibition(
    database_uri: str,
    folder_path: str,
    dry_run: bool,
    ssh_config: SSHConfig,
) -> None:
    """Run the virtual exhibition creation script."""
    parsed = parse_virtual_exhibition_folder(folder_path)

    database_client = DatabaseClient(database_uri)
    ssh_file_manager = SSHFileManager(ssh_config)
    cli_service = GogolCLIService(database_client, ssh_file_manager, dry_run)

    exhibition_url = await cli_service.create_virtual_exhibition(parsed)
    typer.echo(f"\n✓ Created virtual exhibition {parsed.title} — {exhibition_url}")


def _collect_docx_files(folder_path: str) -> list[str]:
    return sorted(
        f for f in os.listdir(folder_path) if f.endswith(".docx") and not f.startswith("~$")
    )


def _collect_image_files(folder_path: str) -> dict[str, str]:
    return {
        f: os.path.join(folder_path, f)
        for f in os.listdir(folder_path)
        if f.lower().endswith((".png", ".jpg", ".jpeg", ".gif"))
    }


def _pick_manual_image(image_files: dict[str, str]) -> tuple[bytes | None, str | None]:
    if not image_files:
        return None, None

    typer.echo("\nAvailable images:")
    sorted_names = sorted(image_files.keys())
    for idx, img_name in enumerate(sorted_names, 1):
        typer.echo(f"  {idx}. {img_name}")

    choice = typer.prompt("Select image (number or skip with 'n')", default="n")
    if choice.lower() == "n" or not choice.isdigit():
        return None, None

    selected_idx = int(choice) - 1
    if selected_idx < 0 or selected_idx >= len(sorted_names):
        return None, None

    selected = sorted_names[selected_idx]
    with open(image_files[selected], "rb") as f:
        return f.read(), selected


def _pick_image_for_event(
    event_date: datetime,
    image_files: dict[str, str],
    docx_stem: str = "",
) -> tuple[bytes | None, str | None]:
    matched_image: str | None = None

    # Prefer an image whose stem matches the docx filename exactly
    if docx_stem:
        for img_file in image_files:
            if os.path.splitext(img_file)[0] == docx_stem:
                matched_image = img_file
                break

    # Fall back to date-based matching
    if matched_image is None:
        event_date_str = event_date.strftime("%d.%m")
        for img_file in image_files:
            if re.search(r"\d{2}\.\d{2}", img_file) and event_date_str.replace(
                ".", ""
            ) in img_file.replace(".", ""):
                matched_image = img_file
                break

    if matched_image is not None:
        typer.echo(f"Auto-matched image: {matched_image}")
        if typer.confirm("Use this image?", default=True):
            with open(image_files[matched_image], "rb") as f:
                return f.read(), matched_image

    return _pick_manual_image(image_files)


def _load_default_event_image() -> tuple[bytes | None, str | None]:
    default_image_filename = "рояль.jpg"
    default_image_path = Path(__file__).resolve().parent / "resources" / default_image_filename

    if not default_image_path.exists():
        return None, None

    with default_image_path.open("rb") as f:
        return f.read(), default_image_filename


async def _process_single_event(
    cli_service: GogolCLIService,
    docx_path: str,
    docx_file: str,
    image_files: dict[str, str],
    force_inactive: bool = False,
) -> None:
    typer.echo(f"\n{'=' * 60}")
    typer.echo(f"Processing: {docx_file}")
    typer.echo(f"{'=' * 60}")

    parsed_events = parse_event_file(docx_path)
    for number, parsed_event in enumerate(parsed_events, 1):
        if len(parsed_events) > 1:
            typer.echo(f"\n--- Event {number}/{len(parsed_events)} in this file ---")
        await _create_event(
            cli_service=cli_service,
            parsed_event=parsed_event,
            docx_file=docx_file,
            image_files=image_files,
            force_inactive=force_inactive,
        )


async def _create_event(
    cli_service: GogolCLIService,
    parsed_event: ParsedEvent,
    docx_file: str,
    image_files: dict[str, str],
    force_inactive: bool,
) -> None:
    confirmed_event = _prompt_event_details(parsed_event)

    if confirmed_event.image_data:
        matched_image_data = confirmed_event.image_data
        matched_image_filename = confirmed_event.image_filename
    else:
        matched_image_data, matched_image_filename = _pick_image_for_event(
            confirmed_event.date_times[0],
            image_files,
            docx_stem=os.path.splitext(docx_file)[0],
        )
        if matched_image_data is None or matched_image_filename is None:
            matched_image_data, matched_image_filename = _load_default_event_image()
            if matched_image_data is not None and matched_image_filename is not None:
                typer.echo(f"Using default image: {matched_image_filename}")

    # Process each date/time occurrence
    for idx, event_date_time in enumerate(confirmed_event.date_times):
        is_active = False if force_inactive else confirmed_event.is_active
        event_data: EventData = {
            "name": confirmed_event.name,
            "event_date_time": event_date_time,
            "description_html": confirmed_event.description,
            "price": confirmed_event.price,
            "purchase_link": (
                confirmed_event.purchase_links[idx]
                if confirmed_event.purchase_links
                else confirmed_event.purchase_link
            ),
            "registration_link": confirmed_event.registration_link,
            "tags": confirmed_event.tags,
            "address": confirmed_event.address,
            "is_active": is_active,
        }
        await cli_service.add_event(
            event_data=event_data,
            image_data=matched_image_data,
            image_filename=matched_image_filename,
            inline_images=confirmed_event.inline_images,
        )

    typer.echo("✓ Event created successfully")


def _pair_images_with_books(
    books: list[ParsedBookEntry],
    image_files: dict[str, str],
) -> list[tuple[bytes | None, str | None]]:
    """Show the proposed alphabetical image→book mapping, confirm, then load bytes."""
    sorted_images = sorted(image_files.keys())

    typer.echo("\nProposed image → book pairing (alphabetical order):")
    for i, book in enumerate(books):
        img_name = sorted_images[i] if i < len(sorted_images) else "(no image)"
        typer.echo(f"  {i + 1}. {book.bib.title[:55]:<55} → {img_name}")

    use_mapping = typer.confirm("\nUse this alphabetical mapping?", default=True)

    pairs: list[tuple[bytes | None, str | None]] = []
    for i, book in enumerate(books):
        if use_mapping and i < len(sorted_images):
            img_name = sorted_images[i]
            with open(image_files[img_name], "rb") as f:
                pairs.append((f.read(), img_name))
        else:
            typer.echo(f"\nSelect image for book {i + 1}: {book.bib.title[:60]}")
            pairs.append(_pick_manual_image(image_files))

    return pairs


async def add_books(
    database_uri: str,
    folder_path: str,
    section_id: int,
    dry_run: bool,
    ssh_config: SSHConfig,
) -> None:
    """Parse the joint .docx and add books to an existing section."""
    all_docx = [
        f
        for f in os.listdir(folder_path)
        if f.lower().endswith((".doc", ".docx")) and not f.startswith("~$")
    ]
    if not all_docx:
        typer.echo(f"No .doc/.docx files found in {folder_path}")
        return
    if len(all_docx) > 1:
        typer.echo(f"Multiple doc files found; using: {sorted(all_docx)[0]}")
    docx_path = os.path.join(folder_path, sorted(all_docx)[0])

    books = parse_books_file(docx_path)

    image_files = _collect_image_files(folder_path)
    images = _pair_images_with_books(books, image_files)

    yesterday_date = datetime.now().date() - timedelta(days=1)
    active_from = datetime(yesterday_date.year, yesterday_date.month, yesterday_date.day, 15, 0, 0)

    database_client = DatabaseClient(database_uri)
    ssh_file_manager = SSHFileManager(ssh_config)
    cli_service = GogolCLIService(database_client, ssh_file_manager, dry_run)

    section_name = (
        "Гоголиана" if section_id == const.BOOK_SECTION_GOGOLIANA_ID else "Новые поступления"
    )
    await cli_service.add_books(books, images, section_id, active_from, section_name)
    typer.echo(f"\n✓ Added {len(books)} book(s) to «{section_name}»")


def _select_news_images(
    image_files: dict[str, str],
) -> tuple[tuple[bytes, str], list[tuple[bytes, str]]]:
    """Pick the preview image and the gallery images out of *image_files*.

    With a single image, it becomes the preview and the gallery stays empty.
    With multiple images, the alphabetically-first one is proposed as the preview;
    the user confirms it (or picks another one manually) and separately confirms
    whether that same image should *also* be added to the gallery. Every other
    image is always added to the gallery.
    """
    sorted_names = sorted(image_files.keys())

    def _read(name: str) -> bytes:
        with open(image_files[name], "rb") as f:
            return f.read()

    if len(sorted_names) == 1:
        only = sorted_names[0]
        return (_read(only), only), []

    first = sorted_names[0]
    use_first = typer.confirm(
        f"\nUse '{first}' (alphabetically first) as the preview image?", default=True
    )

    if use_first:
        preview_name = first
        also_gallery = typer.confirm(f"Also add '{first}' to the gallery?", default=False)
        gallery_names = sorted_names[1:]
        if also_gallery:
            gallery_names = [first, *gallery_names]
    else:
        typer.echo("\nSelect the preview image:")
        preview_data, preview_name = _pick_manual_image(image_files)
        if preview_name is None or preview_data is None:
            raise ValueError("A preview image is required to add news.")
        gallery_names = [n for n in sorted_names if n != preview_name]
        return (preview_data, preview_name), [(_read(n), n) for n in gallery_names]

    return (_read(preview_name), preview_name), [(_read(n), n) for n in gallery_names]


async def add_news(
    database_uri: str,
    folder_path: str,
    dry_run: bool,
    ssh_config: SSHConfig,
    partners: bool = False,
) -> None:
    """Parse a folder's .docx and images and add a news entry."""
    all_docx = [
        f
        for f in os.listdir(folder_path)
        if f.lower().endswith((".doc", ".docx")) and not f.startswith("~$")
    ]
    if not all_docx:
        typer.echo(f"No .doc/.docx files found in {folder_path}")
        return
    if len(all_docx) > 1:
        typer.echo(f"Multiple doc files found; using: {sorted(all_docx)[0]}")
    docx_path = os.path.join(folder_path, sorted(all_docx)[0])

    parsed = parse_news_file(docx_path)

    image_files = _collect_image_files(folder_path)
    if not image_files:
        typer.echo(f"No images found in {folder_path}")
        return

    preview_image, gallery_images = _select_news_images(image_files)

    tags = const.NEWS_TAG_PARTNERS if partners else const.NEWS_TAG_DEFAULT
    active_from = datetime.now()

    database_client = DatabaseClient(database_uri)
    ssh_file_manager = SSHFileManager(ssh_config)
    cli_service = GogolCLIService(database_client, ssh_file_manager, dry_run)

    news_id = await cli_service.add_news(parsed, preview_image, gallery_images, tags, active_from)
    typer.echo(f"\n✓ Added news «{parsed.title}» (id={news_id}, tags={tags})")


def _select_art_exhibition_images(
    image_files: dict[str, str],
) -> tuple[tuple[bytes, str], tuple[bytes, str], list[tuple[bytes, str]]]:
    """Pick the preview and detail images out of *image_files*; the rest go to the gallery.

    With a single image, it is used for both the preview and the detail picture, and
    the gallery stays empty. With multiple images, the user picks a preview image and
    a detail image (defaulting to the first two, alphabetically); every remaining image
    is added to the gallery.
    """
    sorted_names = sorted(image_files.keys())

    def _read(name: str) -> bytes:
        with open(image_files[name], "rb") as f:
            return f.read()

    if len(sorted_names) == 1:
        only = sorted_names[0]
        image = (_read(only), only)
        return image, image, []

    typer.echo("\nAvailable images:")
    for idx, name in enumerate(sorted_names, 1):
        typer.echo(f"  {idx}. {name}")

    def _prompt_choice(label: str, default_idx: int) -> str:
        while True:
            choice = typer.prompt(f"Select {label} image (number)", default=str(default_idx))
            if choice.isdigit() and 1 <= int(choice) <= len(sorted_names):
                return sorted_names[int(choice) - 1]
            typer.echo("  Invalid selection, try again.")

    preview_name = _prompt_choice("preview", 1)
    detail_name = _prompt_choice("detail", 2 if len(sorted_names) > 1 else 1)

    used = {preview_name, detail_name}
    gallery_names = [n for n in sorted_names if n not in used]

    return (
        (_read(preview_name), preview_name),
        (_read(detail_name), detail_name),
        [(_read(n), n) for n in gallery_names],
    )


async def add_art_exhibition(
    database_uri: str,
    folder_path: str,
    dry_run: bool,
    ssh_config: SSHConfig,
) -> None:
    """Parse a folder's .doc/.docx and images and add an art exhibition."""
    all_docx = [
        f
        for f in os.listdir(folder_path)
        if f.lower().endswith((".doc", ".docx")) and not f.startswith("~$")
    ]
    if not all_docx:
        typer.echo(f"No .doc/.docx files found in {folder_path}")
        return
    if len(all_docx) > 1:
        typer.echo(f"Multiple doc files found; using: {sorted(all_docx)[0]}")
    docx_path = os.path.join(folder_path, sorted(all_docx)[0])

    parsed = parse_art_exhibition_file(docx_path)

    image_files = _collect_image_files(folder_path)
    if not image_files:
        typer.echo(f"No images found in {folder_path}")
        return

    preview_image, detail_image, gallery_images = _select_art_exhibition_images(image_files)

    parsed.new_wing = typer.confirm(
        "\nPlace in the new wing (otherwise the exhibition hall)?", default=parsed.new_wing
    )
    parsed.ticket_url = typer.prompt("Ticket link (empty for none)", default=parsed.ticket_url)

    typer.echo("\nExhibition dates (shown on the exhibition page):")
    exhibit_from, exhibit_to = _prompt_dates(parsed.exhibit_from, parsed.exhibit_to)

    database_client = DatabaseClient(database_uri)
    ssh_file_manager = SSHFileManager(ssh_config)
    cli_service = GogolCLIService(database_client, ssh_file_manager, dry_run)

    exhibition_id = await cli_service.add_art_exhibition(
        parsed, preview_image, detail_image, gallery_images, exhibit_from, exhibit_to
    )
    typer.echo(f"\n✓ Added art exhibition «{parsed.title}» (id={exhibition_id})")


async def add_events(
    database_uri: str,
    folder_path: str,
    dry_run: bool,
    ssh_config: SSHConfig,
    inactive: bool = False,
) -> None:
    """Run the event creation script with improved structure."""
    database_client = DatabaseClient(database_uri)
    ssh_file_manager = SSHFileManager(ssh_config)
    cli_service = GogolCLIService(database_client, ssh_file_manager, dry_run)

    all_docx = _collect_docx_files(folder_path)

    if not all_docx:
        typer.echo(f"No .docx files found in {folder_path}")
        return

    image_files = _collect_image_files(folder_path)

    for docx_file in sorted(all_docx):
        docx_path = os.path.join(folder_path, docx_file)
        await _process_single_event(
            cli_service=cli_service,
            docx_path=docx_path,
            docx_file=docx_file,
            image_files=image_files,
            force_inactive=inactive,
        )


def resize_images(folder_path: str, dry_run: bool) -> None:
    """Convert every image in *folder_path* to JPG, resized so its largest side is 780px.

    Images already in JPG format are resized in place. Images converted from
    another format (PNG, TIFF, ...) are saved under the same base name with a
    .jpg extension, and the original file is removed.
    """
    folder = Path(folder_path)
    max_dim = const.LOCAL_IMAGE_MAX_DIM

    for fname in sorted(os.listdir(folder_path)):
        ext = os.path.splitext(fname)[1].lower()
        if ext not in const.LOCAL_IMAGE_EXTS:
            continue

        src_path = folder / fname
        dest_path = folder / f"{src_path.stem}.jpg"
        # On case-insensitive filesystems (e.g. macOS default), "a.JPG" and "a.jpg"
        # name the same file even though the Path strings differ.
        same_file = dest_path.exists() and os.path.samefile(src_path, dest_path)

        with Image.open(src_path) as src_img:
            img = src_img.convert("RGB")
            w, h = img.size
            scale = max_dim / max(w, h)
            new_w, new_h = max(1, round(w * scale)), max(1, round(h * scale))
            resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

        if dry_run:
            typer.echo(f"[dry-run] {fname} -> {dest_path.name} ({new_w}x{new_h})")
            continue

        resized.save(dest_path, format="JPEG", quality=90)
        if not same_file and src_path.exists():
            src_path.unlink()

        typer.echo(f"{fname} -> {dest_path.name} ({new_w}x{new_h})")
