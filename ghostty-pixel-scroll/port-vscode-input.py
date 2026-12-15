from pathlib import Path

def edit(file, old, new):
    path = Path(file)
    text = path.read_text()
    assert text.count(old) == 1, file
    path.write_text(text.replace(old, new))

surface = 'src/apprt/gtk/class/surface.zig'
edit(surface, '''        /// True when we have a precision scroll in progress
        precision_scroll: bool = false,''', '''        // Record the first precision event for this experimental build.
        reported_precision_scroll: bool = false,''')
edit(surface, '        priv.precision_scroll = false;\n        priv.cursor_pos', '        priv.reported_precision_scroll = false;\n        priv.cursor_pos')
edit(surface, '''    fn ecMouseScrollVerticalPrecisionBegin(
        _: *gtk.EventControllerScroll,
        self: *Self,
    ) callconv(.c) void {
        self.private().precision_scroll = true;
    }

    fn ecMouseScrollVerticalPrecisionEnd(
        _: *gtk.EventControllerScroll,
        self: *Self,
    ) callconv(.c) void {
        self.private().precision_scroll = false;
    }

''', '')
edit(surface, '''    fn ecMouseScrollVertical(
        _: *gtk.EventControllerScroll,''', '''    fn ecMouseScrollVertical(
        ec: *gtk.EventControllerScroll,''')
edit(surface, '''        // Multiply precision scrolls by 10 to get a better response from
        // touchpad scrolling
        const multiplier: f64 = if (priv.precision_scroll) 10.0 else 1.0;
        const scroll_mods: input.ScrollMods = .{
            .precision = priv.precision_scroll,
        };

        const scaled = self.scaledCoordinates(x, y);''', '''        // GTK already distinguishes surface-pixel deltas from wheel detents.
        const precision = ec.getUnit() == .surface;
        const scroll_mods: input.ScrollMods = .{ .precision = precision };

        // VS Code normalizes pixel-mode wheel deltas by 40 in StandardWheelEvent
        // and multiplies by 50 in ScrollableElement. Touchpad updates are direct.
        // Convert GTK logical pixels to framebuffer pixels exactly once.
        const scaled = self.scaledCoordinates(x, y);
        const multiplier: f64 = if (precision) 50.0 / 40.0 else 1.0;
        if (precision and !priv.reported_precision_scroll) {
            priv.reported_precision_scroll = true;
            log.warn("pixel-scroll test received a GTK surface delta: y={d}", .{y});
        }''')
edit(surface, '''            class.bindTemplateCallback("scroll_vertical_begin", &ecMouseScrollVerticalPrecisionBegin);
            class.bindTemplateCallback("scroll_vertical_end", &ecMouseScrollVerticalPrecisionEnd);
''', '')
ui = 'src/apprt/gtk/ui/1.2/surface.blp'
edit(ui, '''      scroll-begin => $scroll_vertical_begin();
      scroll-end => $scroll_vertical_end();
''', '')
renderer = 'src/renderer/generic.zig'
edit(renderer, '''        cells_rebuilt: bool = false,''', '''        cells_rebuilt: bool = false,
        reported_pixel_scroll: bool = false,''')
edit(renderer, '''                        self.uniforms.scroll_pixels = critical.scroll_pixels;
                        self.cells_rebuilt = true;''', '''                        self.uniforms.scroll_pixels = critical.scroll_pixels;
                        self.cells_rebuilt = true;
                        if (critical.scroll_pixels > 0 and !self.reported_pixel_scroll) {
                            self.reported_pixel_scroll = true;
                            log.warn("pixel-scroll test queued a frame with a {d}-pixel offset", .{critical.scroll_pixels});
                        }''')
