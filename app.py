import csv
import json
import threading
import webbrowser
from collections import deque
from datetime import datetime
from pathlib import Path

import customtkinter as ctk

from scraper import ScrapeResult, scrape_profile, detect_platform


APP_TITLE = "KOL Contact Finder"
MAX_HISTORY = 10


class KOLContactFinder(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("980x720")
        self.minsize(900, 640)
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.history = deque(maxlen=MAX_HISTORY)
        self.current_result: ScrapeResult | None = None

        self._build_layout()

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        container = ctk.CTkFrame(self, corner_radius=18)
        container.grid(row=0, column=0, padx=24, pady=24, sticky="nsew")
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(3, weight=1)

        header = ctk.CTkFrame(container, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 10))
        header.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(header, text=APP_TITLE, font=ctk.CTkFont(size=24, weight="bold"))
        title.grid(row=0, column=0, sticky="w")

        self.mode_switch = ctk.CTkSwitch(
            header, text="Dark mode", command=self._toggle_mode
        )
        self.mode_switch.grid(row=0, column=1, sticky="e")

        input_frame = ctk.CTkFrame(container, corner_radius=16)
        input_frame.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 12))
        input_frame.grid_columnconfigure(0, weight=1)

        self.url_entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="Paste a YouTube, X, Instagram, or Telegram profile link",
            height=48,
            corner_radius=12,
        )
        self.url_entry.grid(row=0, column=0, padx=16, pady=16, sticky="ew")
        self.url_entry.bind("<KeyRelease>", self._on_url_change)

        platform_frame = ctk.CTkFrame(container, fg_color="transparent")
        platform_frame.grid(row=2, column=0, padx=20, pady=(0, 6), sticky="ew")
        platform_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.platform_badges = {
            "youtube": self._make_badge(platform_frame, "▶ YouTube", 0),
            "twitter": self._make_badge(platform_frame, "𝕏 X", 1),
            "instagram": self._make_badge(platform_frame, "📸 Instagram", 2),
            "telegram": self._make_badge(platform_frame, "✈ Telegram", 3),
        }

        action_frame = ctk.CTkFrame(container, fg_color="transparent")
        action_frame.grid(row=3, column=0, padx=20, pady=(4, 12), sticky="ew")
        action_frame.grid_columnconfigure(0, weight=1)

        self.analyze_button = ctk.CTkButton(
            action_frame,
            text="Analyze Profile",
            height=48,
            corner_radius=12,
            command=self._start_analysis,
        )
        self.analyze_button.grid(row=0, column=0, sticky="ew")

        self.spinner_frame = ctk.CTkFrame(container, fg_color="transparent")
        self.spinner_frame.grid(row=4, column=0, padx=20, pady=(0, 8), sticky="ew")
        self.spinner_frame.grid_columnconfigure(0, weight=1)

        self.progress = ctk.CTkProgressBar(self.spinner_frame)
        self.progress.configure(mode="indeterminate")
        self.progress.grid(row=0, column=0, sticky="ew")
        self.progress_label = ctk.CTkLabel(self.spinner_frame, text="Scanning profile…")
        self.progress_label.grid(row=1, column=0, pady=(4, 0))
        self._set_loading(False)

        self.error_label = ctk.CTkLabel(container, text="", text_color="#E57373")
        self.error_label.grid(row=5, column=0, padx=20, sticky="w")

        body = ctk.CTkFrame(container, corner_radius=16)
        body.grid(row=6, column=0, sticky="nsew", padx=20, pady=(8, 16))
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.results_frame = ctk.CTkScrollableFrame(body, corner_radius=12)
        self.results_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 12), pady=12)
        self.results_frame.grid_columnconfigure(0, weight=1)

        self.history_frame = ctk.CTkFrame(body, corner_radius=12)
        self.history_frame.grid(row=0, column=1, sticky="nsew", pady=12)
        self.history_frame.grid_columnconfigure(0, weight=1)

        history_title = ctk.CTkLabel(
            self.history_frame,
            text="Recent scans",
            font=ctk.CTkFont(weight="bold"),
        )
        history_title.grid(row=0, column=0, padx=12, pady=(12, 4), sticky="w")

        self.history_list = ctk.CTkTextbox(self.history_frame, height=280, wrap="none")
        self.history_list.grid(row=1, column=0, padx=12, pady=(0, 12), sticky="nsew")
        self.history_list.configure(state="disabled")

        action_bar = ctk.CTkFrame(self.history_frame, fg_color="transparent")
        action_bar.grid(row=2, column=0, padx=12, pady=(0, 12), sticky="ew")
        action_bar.grid_columnconfigure(0, weight=1)

        self.copy_all_button = ctk.CTkButton(
            action_bar,
            text="Copy all contacts",
            command=self._copy_all_contacts,
        )
        self.copy_all_button.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        self.export_button = ctk.CTkButton(
            action_bar, text="Export CSV", command=self._export_csv
        )
        self.export_button.grid(row=1, column=0, sticky="ew")

        self._render_empty_state()

    def _make_badge(self, parent: ctk.CTkFrame, text: str, column: int) -> ctk.CTkLabel:
        badge = ctk.CTkLabel(
            parent,
            text=text,
            corner_radius=12,
            padx=12,
            pady=6,
            fg_color="#E0E7FF",
            text_color="#1E3A8A",
        )
        badge.grid(row=0, column=column, padx=4, sticky="ew")
        return badge

    def _toggle_mode(self) -> None:
        new_mode = "Dark" if self.mode_switch.get() == 1 else "Light"
        ctk.set_appearance_mode(new_mode)

    def _on_url_change(self, _event=None) -> None:
        url = self.url_entry.get().strip()
        platform = detect_platform(url) if url else None
        self._highlight_platform(platform)

    def _highlight_platform(self, platform: str | None) -> None:
        for key, badge in self.platform_badges.items():
            if key == platform:
                badge.configure(fg_color="#6366F1", text_color="white")
            else:
                badge.configure(fg_color="#E0E7FF", text_color="#1E3A8A")

    def _set_loading(self, loading: bool) -> None:
        if loading:
            self.progress.start()
            self.progress.grid()
            self.progress_label.grid()
        else:
            self.progress.stop()
            self.progress.grid_remove()
            self.progress_label.grid_remove()

    def _start_analysis(self) -> None:
        url = self.url_entry.get().strip()
        if not url:
            self._show_error("Please paste a profile link to continue.")
            return
        self._show_error("")
        self._set_loading(True)
        self.analyze_button.configure(state="disabled")
        threading.Thread(target=self._analyze, args=(url,), daemon=True).start()

    def _analyze(self, url: str) -> None:
        try:
            result = scrape_profile(url)
            self.current_result = result
            self.history.appendleft((datetime.now(), result))
            self.after(0, self._render_results)
        except PermissionError:
            self.after(0, lambda: self._show_error("Profile is private or restricted."))
            self.after(0, self._render_empty_state)
        except ValueError as exc:
            self.after(0, lambda: self._show_error(str(exc)))
            self.after(0, self._render_empty_state)
        except Exception:
            self.after(0, lambda: self._show_error("We couldn't scan this profile right now."))
            self.after(0, self._render_empty_state)
        finally:
            self.after(0, lambda: self.analyze_button.configure(state="normal"))
            self.after(0, lambda: self._set_loading(False))

    def _show_error(self, message: str) -> None:
        self.error_label.configure(text=message)

    def _render_empty_state(self) -> None:
        for widget in self.results_frame.winfo_children():
            widget.destroy()
        empty = ctk.CTkLabel(
            self.results_frame,
            text="Paste a profile link and click Analyze to see contact details.",
            text_color="#94A3B8",
        )
        empty.grid(row=0, column=0, padx=16, pady=24, sticky="w")

    def _render_results(self) -> None:
        if not self.current_result:
            return
        for widget in self.results_frame.winfo_children():
            widget.destroy()

        has_contacts = any(
            [
                self.current_result.emails,
                self.current_result.telegram_usernames,
                self.current_result.social_links.get("whatsapp"),
                self.current_result.social_links.get("discord"),
                self.current_result.social_links.get("websites"),
                self.current_result.social_links.get("youtube"),
                self.current_result.social_links.get("twitter"),
                self.current_result.social_links.get("instagram"),
                self.current_result.social_links.get("telegram"),
            ]
        )
        if not has_contacts:
            self._show_error("No contact links found.")
        else:
            self._show_error("")

        self._render_section("Profile Info", [
            ("Platform", self.current_result.platform.title()),
            ("Profile URL", self.current_result.profile_url),
            ("Username", self.current_result.username),
            ("Display Name", self.current_result.display_name),
            ("Bio", self.current_result.bio_text),
        ])

        contact_items = [
            ("Emails", ", ".join(self.current_result.emails)),
            (
                "Telegram usernames",
                ", ".join(f"@{u}" for u in self.current_result.telegram_usernames),
            ),
            ("WhatsApp", ", ".join(self.current_result.social_links.get("whatsapp", []))),
            ("Discord", ", ".join(self.current_result.social_links.get("discord", []))),
        ]
        self._render_section("Contact Info", contact_items)

        social_items = []
        for key in ("youtube", "twitter", "instagram", "telegram"):
            social_items.append((key.title(), ", ".join(self.current_result.social_links.get(key, []))))
        self._render_section("Social Links", social_items)

        website_items = [("Other websites", ", ".join(self.current_result.social_links.get("websites", [])))]
        self._render_section("Other Websites", website_items)

        json_section = json.dumps(self.current_result.to_dict(), indent=2)
        self._render_section("Structured Output", [("JSON", json_section)])

        self._render_history()

    def _render_section(self, title: str, items: list[tuple[str, str]]) -> None:
        section = ctk.CTkFrame(self.results_frame, corner_radius=12)
        section.grid(sticky="ew", padx=12, pady=(0, 12))
        section.grid_columnconfigure(0, weight=1)

        header = ctk.CTkLabel(section, text=title, font=ctk.CTkFont(weight="bold"))
        header.grid(row=0, column=0, sticky="w", padx=12, pady=(10, 4))

        row = 1
        for label, value in items:
            if not value:
                value = "No data found"
            item_frame = ctk.CTkFrame(section, fg_color="transparent")
            item_frame.grid(row=row, column=0, sticky="ew", padx=12, pady=4)
            item_frame.grid_columnconfigure(1, weight=1)

            label_widget = ctk.CTkLabel(item_frame, text=label, text_color="#64748B")
            label_widget.grid(row=0, column=0, sticky="w")

            value_label = ctk.CTkLabel(item_frame, text=value, wraplength=520, justify="left")
            value_label.grid(row=0, column=1, sticky="w", padx=(8, 8))
            value_label.bind("<Button-1>", lambda _e, v=value: self._open_link(v))

            copy_button = ctk.CTkButton(
                item_frame,
                text="Copy",
                width=60,
                command=lambda v=value: self._copy_to_clipboard(v),
            )
            copy_button.grid(row=0, column=2, sticky="e")

            row += 1

    def _render_history(self) -> None:
        self.history_list.configure(state="normal")
        self.history_list.delete("1.0", "end")
        for timestamp, result in self.history:
            line = f"{timestamp.strftime('%H:%M')} • {result.platform.title()} • {result.profile_url}\n"
            self.history_list.insert("end", line)
        self.history_list.configure(state="disabled")

    def _open_link(self, value: str) -> None:
        if value.startswith("http"):
            webbrowser.open_new_tab(value)

    def _copy_to_clipboard(self, value: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(value)

    def _copy_all_contacts(self) -> None:
        if not self.current_result:
            self._show_error("Nothing to copy yet.")
            return
        contacts = {
            "emails": self.current_result.emails,
            "telegram_usernames": [f"@{u}" for u in self.current_result.telegram_usernames],
            "whatsapp": self.current_result.social_links.get("whatsapp", []),
            "discord": self.current_result.social_links.get("discord", []),
        }
        self._copy_to_clipboard(json.dumps(contacts, indent=2))
        self._show_error("Contacts copied to clipboard.")

    def _export_csv(self) -> None:
        if not self.current_result:
            self._show_error("No data to export yet.")
            return
        export_path = Path.home() / "kol_contact_export.csv"
        with export_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["Category", "Value"])
            writer.writerow(["Platform", self.current_result.platform])
            writer.writerow(["Profile URL", self.current_result.profile_url])
            writer.writerow(["Username", self.current_result.username])
            writer.writerow(["Display Name", self.current_result.display_name])
            writer.writerow(["Bio", self.current_result.bio_text])
            for email in self.current_result.emails:
                writer.writerow(["Email", email])
            for handle in self.current_result.telegram_usernames:
                writer.writerow(["Telegram", f"@{handle}"])
            for key, values in self.current_result.social_links.items():
                for value in values:
                    writer.writerow([key.title(), value])
        self._show_error(f"Exported to {export_path}")


if __name__ == "__main__":
    app = KOLContactFinder()
    app.mainloop()
