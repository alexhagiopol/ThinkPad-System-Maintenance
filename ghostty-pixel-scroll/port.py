from pathlib import Path


def edit(file, old, new):
    path = Path(file)
    src = path.read_text()
    assert src.count(old) == 1, (file, old[:100], src.count(old))
    path.write_text(src.replace(old, new))


edit('src/renderer/State.zig', '    mods: inputpkg.Mods = .{},\n};', '''    mods: inputpkg.Mods = .{},

    /// Fraction of the next history row visible below this viewport.
    scroll: Scroll = .{},

    pub const Scroll = struct {
        anchor: ?terminalpkg.PageList.Pin = null,
        pixels: f64 = 0,
        cell_height: u32 = 0,

        pub fn allowed(t: *const terminalpkg.Terminal) bool {
            const screen = t.screens.active;
            if (t.screens.active_key != .primary or
                t.flags.mouse_event != .none) return false;
            if (@hasField(@TypeOf(screen.kitty_images), "placements")) {
                if (screen.kitty_images.placements.count() != 0) return false;
            }
            return true;
        }

        pub fn offset(self: Scroll, t: *const terminalpkg.Terminal, cell_height: u32) f64 {
            const anchor = self.anchor orelse return 0;
            if (self.cell_height != cell_height or !allowed(t)) return 0;
            return if (anchor.eql(t.screens.active.pages.getTopLeft(.viewport)))
                self.pixels
            else
                0;
        }
    };
};''')
edit('src/Surface.zig', '''    const y: ScrollAmount = if (yoff == 0) .{} else y: {
        // We use cell_size to determine if we have accumulated enough to trigger a scroll
        const cell_size: f64 = @floatFromInt(self.size.cell.height);

        // If we have precision scroll, yoff is the number of pixels to scroll. In non-precision
        // scroll, yoff is the number of wheel ticks. Some mice are capable of reporting fractional
        // wheel ticks, which don't necessarily get reported as precision scrolls. We normalize all
        // scroll events to pixels by multiplying the wheel tick value and the cell size. This means
        // that a wheel tick of 1 results in single scroll event.
        const yoff_adjusted: f64 = if (scroll_mods.precision)
            yoff * self.config.mouse_scroll_multiplier.precision
        else yoff_adjusted: {
            // Round out the yoff to an absolute minimum of 1. macos tries to
            // simulate precision scrolling with non precision events by
            // ramping up the magnitude of the offsets as it detects faster
            // scrolling. Single click (very slow) scrolls are reported with a
            // magnitude of 0.1 which would normally require a few clicks
            // before we register an actual scroll event (depending on cell
            // height and the mouse_scroll_multiplier setting).
            const yoff_max: f64 = if (yoff > 0)
                @max(yoff, 1)
            else
                @min(yoff, -1);

            break :yoff_adjusted yoff_max * cell_size * self.config.mouse_scroll_multiplier.discrete;
        };

''', '''    const cell_height: f64 = @floatFromInt(self.size.cell.height);
    const gtk_wheel = apprt.runtime == apprt.gtk and !scroll_mods.precision;
    const y_pixels: f64 = if (scroll_mods.precision)
        yoff * self.config.mouse_scroll_multiplier.precision
    else if (gtk_wheel)
        // GDK wheel deltas are in detents, including fractions of a detent.
        yoff * cell_height * self.config.mouse_scroll_multiplier.discrete
    else
        // Preserve the minimum tick for embedded runtimes such as macOS,
        // which report slow wheel clicks as fractional non-precision deltas.
        (if (yoff > 0) @max(yoff, 1) else @min(yoff, -1)) *
            cell_height * self.config.mouse_scroll_multiplier.discrete;

    const y: ScrollAmount = if (yoff == 0 or cell_height == 0) .{} else y: {
''')
edit('src/Surface.zig', '''        const poff: f64 = self.mouse.pending_scroll_y + yoff_adjusted;

        // If the new offset is less than a single unit of scroll, we save
        // the new pending value and do not scroll yet.
        if (@abs(poff) < cell_size) {
            self.mouse.pending_scroll_y = poff;
            break :y .{};
        }

        // We scroll by the number of rows in the offset and save the remainder
        const amount = poff / cell_size;
        assert(@abs(amount) >= 1);
        self.mouse.pending_scroll_y = poff - (amount * cell_size);

        // Round towards zero.
        const delta: isize = @intFromFloat(@trunc(amount));
''', '''        const poff: f64 = self.mouse.pending_scroll_y + y_pixels;

        // Keep sub-row wheel motion for alternate screen and mouse reporting.
        // Treat tiny floating-point errors near a whole row as exact.
        const rows = poff / cell_height;
        const rounded = @round(rows);
        const amount = if (gtk_wheel and @abs(rows - rounded) < 1e-10)
            rounded
        else
            @trunc(rows);
        self.mouse.pending_scroll_y = if (amount == 0)
            poff
        else
            (rows - amount) * cell_height;

        if (amount == 0) break :y .{};
        const delta: isize = @intFromFloat(amount);
''')
edit('src/Surface.zig', '''        if (y.delta != 0) {
            // Modify our viewport, this requires a lock since it affects''', '''        var pixel_scrolled = false;
        if (comptime builtin.os.tag == .linux) {
            // Align to rows while dragging to keep selection hit testing stable.
            const selecting = self.mouse.click_state[@intFromEnum(input.MouseButton.left)] == .press;
            if ((scroll_mods.precision or gtk_wheel) and yoff != 0 and !selecting and
                rendererpkg.State.Mouse.Scroll.allowed(&self.io.terminal))
            {
                const height = self.size.cell.height;
                const cell: f64 = @floatFromInt(height);
                const t = &self.io.terminal;
                const pages = &t.screens.active.pages;
                const bar = pages.scrollbar();
                if (height > 0 and bar.total > bar.len) {
                    const before: f64 = @floatFromInt(bar.offset);
                    const max: f64 = @floatFromInt(bar.total - bar.len);
                    const pixel = std.math.clamp(
                        before * cell + self.renderer_state.mouse.scroll.offset(t, height) -
                            y_pixels,
                        0,
                        max * cell,
                    );
                    const row = @floor(pixel / cell);
                    const delta: isize = @intFromFloat(row - before);
                    if (delta != 0) t.scrollViewport(.{ .delta = delta });
                    self.renderer_state.mouse.scroll = .{
                        .anchor = pages.getTopLeft(.viewport),
                        .pixels = pixel - row * cell,
                        .cell_height = height,
                    };
                    self.mouse.pending_scroll_y = 0;
                    pixel_scrolled = true;
                }
            }
            if (!pixel_scrolled and yoff != 0) self.renderer_state.mouse.scroll = .{};
        }

        if (!pixel_scrolled and y.delta != 0) {
            // Modify our viewport, this requires a lock since it affects''')
edit('src/Surface.zig', '''    // Always record our latest mouse state
    self.mouse.click_state''', '''    // Mouse hit testing uses whole-row coordinates. Align before a click.
    if (action == .press) {
        self.renderer_state.mutex.lock();
        const had_offset = self.renderer_state.mouse.scroll.pixels != 0;
        self.renderer_state.mouse.scroll = .{};
        self.renderer_state.mutex.unlock();
        if (had_offset) try self.queueRender();
    }

    // Always record our latest mouse state
    self.mouse.click_state''')
edit('src/terminal/render.zig', '''        const s: *Screen = t.screens.active;
        const viewport_pin = s.pages.getTopLeft(.viewport);''','''        return self.updateOverscan(alloc, t, false);
    }

    pub fn updateOverscan(
        self: *RenderState,
        alloc: Allocator,
        t: *Terminal,
        overscan_below: bool,
    ) Allocator.Error!void {
        const s: *Screen = t.screens.active;
        const viewport_pin = s.pages.getTopLeft(.viewport);
        const last_row = s.pages.getBottomRight(.viewport);
        const extra_row = if (overscan_below and
            s.pages.rows < std.math.maxInt(size.CellCountInt))
            if (last_row) |pin| pin.down(1) else null
        else
            null;
        const rows = s.pages.rows + @as(size.CellCountInt, @intFromBool(extra_row != null));''')
edit('src/terminal/render.zig','self.rows != s.pages.rows or','self.rows != rows or')
edit('src/terminal/render.zig','self.rows = s.pages.rows;', 'self.rows = rows;')
edit('src/terminal/render.zig','''        var row_it = s.pages.rowIterator(
            .right_down,
            .{ .viewport = .{} },
            null,
        );''','''        var row_it = if (extra_row) |last|
            viewport_pin.rowIterator(.right_down, last)
        else
            s.pages.rowIterator(.right_down, .{ .viewport = .{} }, null);''')
edit('src/renderer/generic.zig','''                overlay_features: []const Overlay.Feature,
            };''','''                overlay_features: []const Overlay.Feature,
                scroll_pixels: f32,
            };''')
edit('src/renderer/generic.zig','''                // Update our terminal state
                try self.terminal_state.update(self.alloc, state.terminal);''','''                // Give the renderer the row being revealed by precise scroll input.
                const height: u32 = self.grid_metrics.cell_height;
                const scroll_pixels: f32 = if (comptime @hasField(shaderpkg.Uniforms, "scroll_pixels"))
                    @floatCast(@floor(state.mouse.scroll.offset(state.terminal, height)))
                else
                    0;
                try self.terminal_state.updateOverscan(self.alloc, state.terminal, scroll_pixels > 0);
                const has_extra_row = self.terminal_state.rows > state.terminal.screens.active.pages.rows;''')
edit('src/renderer/generic.zig','''                    .overlay_features = overlay_features,
                };''','''                    .overlay_features = overlay_features,
                    .scroll_pixels = if (has_extra_row) scroll_pixels else 0,
                };''')
edit('src/renderer/generic.zig','''                // Build our GPU cells
                self.rebuildCells(''','''                if (comptime @hasField(shaderpkg.Uniforms, "scroll_pixels")) {
                    if (self.uniforms.scroll_pixels != critical.scroll_pixels) {
                        self.uniforms.scroll_pixels = critical.scroll_pixels;
                        self.cells_rebuilt = true;
                    }
                }

                // Build our GPU cells
                self.rebuildCells(''')
edit('src/renderer/generic.zig','''                    .rows = self.cells.size.rows,
                },
                .{
                    .width = self.grid_metrics.cell_width,''','''                    .rows = @min(self.cells.size.rows, self.size.grid().rows),
                },
                .{
                    .width = self.grid_metrics.cell_width,''')
edit('src/renderer/opengl/shaders.zig','''    bools: Bools align(4),

    const Bools''','''    bools: Bools align(4),

    scroll_pixels: f32 align(4) = 0,

    const Bools''')
edit('src/renderer/shaders/glsl/common.glsl','''    uniform uint bools;
};''','''    uniform uint bools;
    uniform float scroll_pixels;
};''')
edit('src/renderer/shaders/glsl/cell_bg.f.glsl','''    ivec2 grid_pos = ivec2(floor((gl_FragCoord.xy - grid_padding.wx) / cell_size));''','''    vec2 pos = gl_FragCoord.xy - grid_padding.wx;
    ivec2 grid_pos = ivec2(floor(pos / cell_size));
    int last_row = int(grid_size.y) - 1;
    if (scroll_pixels > 0.0) {
        // The last buffer row is overscan, outside the visible grid.
        last_row -= 1;
        if (pos.y >= 0.0 && pos.y < float(last_row + 1) * cell_size.y) {
            grid_pos.y = int(floor((pos.y + scroll_pixels) / cell_size.y));
            last_row += 1;
        }
    }''')
edit('src/renderer/shaders/glsl/cell_bg.f.glsl','grid_pos.y > grid_size.y - 1','grid_pos.y > last_row')
edit('src/renderer/shaders/glsl/cell_bg.f.glsl','grid_pos.y = int(grid_size.y) - 1;', 'grid_pos.y = last_row;')
edit('src/renderer/shaders/glsl/cell_text.v.glsl','''    cell_pos = cell_pos + size * corner + offset;''','''    cell_pos = cell_pos + size * corner + offset;
    cell_pos.y -= scroll_pixels;''')
edit('src/renderer/shaders/glsl/cell_text.f.glsl','''#include "common.glsl"
''','''#include "common.glsl"

layout(origin_upper_left) in vec4 gl_FragCoord;
''')
edit('src/renderer/shaders/glsl/cell_text.f.glsl','''void main() {
    bool use_linear_blending''','''void main() {
    if (scroll_pixels > 0.0) {
        uvec2 grid_size = unpack2u16(grid_size_packed_2u16);
        float y = gl_FragCoord.y - grid_padding.x;
        if (y < 0.0 || y >= float(grid_size.y - 1u) * cell_size.y) discard;
    }
    bool use_linear_blending''')

render = Path('src/terminal/render.zig')
overscan_test = r'''
test "pixel scroll overscan includes the next history row only while available" {
    const alloc = std.testing.allocator;
    var t = try Terminal.init(alloc, .{ .cols = 10, .rows = 2 });
    defer t.deinit(alloc);

    var stream = t.vtStream();
    defer stream.deinit();
    try stream.nextSlice("A\r\nB\r\nC\r\nD");
    t.scrollViewport(.top);
    const screen = t.screens.active;
    try screen.select(screen.selectAll() orelse unreachable);

    var state: RenderState = .empty;
    defer state.deinit(alloc);
    try state.updateOverscan(alloc, &t, true);
    try std.testing.expectEqual(3, state.rows);
    const cells = state.row_data.items(.cells);
    try std.testing.expectEqual('A', cells[0].get(0).raw.codepoint());
    try std.testing.expectEqual('C', cells[2].get(0).raw.codepoint());
    try std.testing.expect(state.row_data.items(.selection)[2] != null);

    try state.update(alloc, &t);
    try std.testing.expectEqual(2, state.rows);
    t.scrollViewport(.bottom);
    try state.updateOverscan(alloc, &t, true);
    try std.testing.expectEqual(2, state.rows);
}
'''
source = render.read_text()
assert overscan_test not in source, render
render.write_text(source + overscan_test)
