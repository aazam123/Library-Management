// Frappe workspaces have no tabs. Every public workspace of this app shows the same tab bar, with one
// tab per workspace in sidebar order, so a new workspace gets its tab without any change here.
// A tab is named after its workspace unless the page starts with an H3 heading, which then names it.
const MODULE = "library_management";
const TAB_HEADING = /class="[^"]*\bh3\b/;

function get_tab_label(page) {
	const first = JSON.parse(page.content || "[]")[0];
	const is_heading = first?.type === "header" && TAB_HEADING.test(first.data.text);
	return is_heading ? strip_html(first.data.text) : page.title;
}

// A page's theme is the Indicator Color of its Workspace; library_management.bundle.css does the rest
function set_accent(element, page) {
	const color = page.indicator_color || "blue";
	element.style.setProperty("--accent", `var(--${color}-500, var(--blue-500))`);
	element.style.setProperty("--accent-strong", `var(--${color}-700, var(--blue-700))`);
}

// The Icon of a Workspace Shortcut picks its look in library_management.bundle.css
frappe.widget.widget_factory.shortcut = class LibraryShortcut extends frappe.widget.widget_factory.shortcut {
	set_actions() {
		super.set_actions();
		if (this.icon && !this.in_customize_mode) this.widget.attr("data-shortcut-icon", this.icon);
	}
};

frappe.views.Workspace = class LibraryWorkspace extends frappe.views.Workspace {
	show_page(page) {
		const workspace =
			page.public && this.public_pages.find((p) => p.title === page.name && p.module === MODULE);
		this.body.toggleClass("library-workspace", Boolean(workspace));
		if (workspace) set_accent(this.body[0], workspace);
		// Before super: it blocks clicks on every .item-anchor, tabs included, while the page loads
		this.make_tab_bar(page);
		const shown = super.show_page(page);
		// Keep the tabs above the loading skeleton
		this.$tab_bar?.prependTo(this.body);
		return shown;
	}

	setup_customization_buttons(page) {
		this.remove_tab_bar();
		super.setup_customization_buttons(page);
	}

	initialize_editorjs(blocks) {
		super.initialize_editorjs(blocks);
		// Overlapping EditorJS renders mix the blocks of two pages, so run them one after another
		this.editor.isReady.then(() => {
			const render = this.editor.render.bind(this.editor);
			let last = Promise.resolve();
			this.editor.render = (data) => {
				last = last.catch(() => {}).then(() => render(data));
				return last;
			};
		});
	}

	remove_tab_bar() {
		this.$tab_bar?.remove();
		this.$tab_bar = null;
	}

	make_tab_bar({ name, public: is_public }) {
		this.remove_tab_bar();
		const tabs = this.public_pages.filter((page) => page.module === MODULE && !page.is_hidden);
		if (!this.is_read_only || !is_public || !tabs.some((page) => page.title === name)) return;

		this.$tab_bar = $(`<nav class="form-tabs-list workspace-tabs mb-3">
			<ul class="nav form-tabs flex-wrap"></ul>
		</nav>`);
		for (const page of tabs) {
			const $link = $(`<a class="nav-link item-anchor"></a>`)
				.text(__(get_tab_label(page)))
				.attr("href", `/app/${frappe.router.slug(page.title)}`);
			if (page.title === name) $link.addClass("active").attr("aria-current", "page");
			set_accent($link[0], page);
			$(`<li class="nav-item"></li>`).append($link).appendTo(this.$tab_bar.find(".form-tabs"));
		}
	}
};
