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
edit('src/Surface.zig', '''        if (y.delta != 0) {
            // Modify our viewport, this requires a lock since it affects''', '''        if (comptime builtin.os.tag == .linux) {
            // Align to rows while dragging to keep selection hit testing stable.
            const selecting = self.mouse.click_state[@intFromEnum(input.MouseButton.left)] == .press;
            if (scroll_mods.precision and yoff != 0 and !selecting and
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
                            yoff * self.config.mouse_scroll_multiplier.precision,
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
                    return self.queueRender();
                }
            }
            if (yoff != 0) self.renderer_state.mouse.scroll = .{};
        }

        if (y.delta != 0) {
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
