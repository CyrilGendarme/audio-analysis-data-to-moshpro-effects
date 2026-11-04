"""GPU video renderer: one OpenGL fragment shader (moderngl, offscreen).

Same effects and order as the CPU renderer. Rows are rendered top-first, so the
framebuffer reads back directly in the top-down order ffmpeg expects (no flip).
Must be created and used from a single thread (the OpenGL context's thread).
"""

import numpy as np

from .sources import generated_mode, load_image

VERTEX = """
#version 330
in vec2 in_pos;
void main() { gl_Position = vec4(in_pos, 0.0, 1.0); }
"""

FRAGMENT = """
#version 330
uniform sampler2D u_src;
uniform vec2 u_res;
uniform float u_time;
uniform int u_mode;          // 0 = image, 1 = plasma, 2 = gradient
uniform float brightness, hue_amount, hue, key_hue, saturation, wobble, melt, shake, zoom,
              bulge, rgb_shift, slices, glitch, posterize, solarize, bleach, glow, grain, flash, speed;
out vec4 frag;

float hash1(float n) { return fract(sin(n * 12.9898 + 78.233) * 43758.5453); }

vec3 generated(vec2 uv, float t) {
    float aspect = u_res.x / u_res.y;
    if (u_mode == 1) {
        vec2 p = vec2(uv.x * aspect, uv.y);
        float v = sin(p.x * 6.0 + t);
        v += sin(6.0 * (p.x * sin(t * 0.5) + p.y * cos(t * 0.33)) + t);
        vec2 c = p + vec2(0.5 * sin(t * 0.2) - aspect / 2.0, 0.5 * cos(t * 0.3) - 0.5);
        v += sin(sqrt(40.0 * dot(c, c) + 1.0) + t);
        return 0.5 + 0.5 * cos(6.2831853 * (v * 0.15 + vec3(0.0, 0.33, 0.67)));
    }
    float a = atan(uv.y - 0.5, (uv.x - 0.5) * aspect) / 6.2831853 + t * 0.05;
    return 0.5 + 0.5 * cos(6.2831853 * (a + vec3(0.0, 0.33, 0.67)));
}

vec3 source(vec2 uv, float lod) {
    uv = fract(uv);
    if (u_mode == 0) return textureLod(u_src, uv, lod).rgb;
    return generated(uv, u_time * (0.2 + speed * 3.0));
}

vec3 rgb2hsv(vec3 c) {
    vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
    vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
    vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
    float d = q.x - min(q.w, q.y);
    return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + 1e-10)), d / (q.x + 1e-10), q.x);
}

vec3 hsv2rgb(vec3 c) {
    vec3 p = abs(fract(c.xxx + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
    return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y);
}

void main() {
    vec2 uv = gl_FragCoord.xy / u_res;   // y = 0 is the TOP row (read back top-down)
    float t = u_time;
    float motion = t * (0.3 + speed * 3.0);

    if (zoom > 0.001) uv = (uv - 0.5) / (1.0 + zoom * 0.5) + 0.5;
    if (bulge > 0.001) {
        vec2 d = uv - 0.5;
        float r = length(vec2(d.x * u_res.x / u_res.y, d.y));
        uv = d * (1.0 - bulge * 0.6 * clamp(1.0 - r * 1.6, 0.0, 1.0)) + 0.5;
    }
    if (shake > 0.001) {
        float s = floor(t * 30.0);
        uv += (vec2(hash1(s), hash1(s + 7.0)) - 0.5) * shake * 0.06;
    }
    if (wobble > 0.001) {
        vec2 base = gl_FragCoord.xy / u_res;
        uv.x += sin(base.y * 12.0 + motion * 8.0) * wobble * 0.03;
        uv.y += cos(base.x * 10.0 + motion * 6.0) * wobble * 0.03;
    }
    if (melt > 0.001) {
        float x = gl_FragCoord.x / u_res.x;
        float drip = 0.5 + 0.5 * sin(x * 25.0 + motion * 2.0) * sin(x * 7.0 - motion);
        uv.y -= drip * melt * 0.2;
    }
    if (slices > 0.001) {
        float band = floor(gl_FragCoord.y / u_res.y * 24.0);
        float tick = floor(t * 12.0);
        uv.x += (hash1(band + tick) - 0.5) * slices * 0.3 * step(0.5, hash1(band * 1.7 + tick));
    }
    if (glitch > 0.001) {
        vec2 block = floor(gl_FragCoord.xy / u_res * vec2(16.0, 9.0));
        float seed = block.x * 1.31 + block.y * 7.77 + floor(t * 20.0);
        if (hash1(seed) < glitch * 0.35)
            uv += (vec2(hash1(seed + 3.1), hash1(seed + 5.7)) - 0.5) * 0.1 * glitch;
    }

    vec3 c;
    if (rgb_shift > 0.001) {
        vec2 off = vec2(rgb_shift * 0.02, 0.0);
        c = vec3(source(uv + off, 0.0).r, source(uv, 0.0).g, source(uv - off, 0.0).b);
    } else {
        c = source(uv, 0.0);
    }

    if (hue_amount > 0.001 || abs(saturation - 0.5) > 0.005) {
        vec3 h = rgb2hsv(c);
        h.x = fract(h.x + hue_amount * (key_hue + hue));
        h.y = clamp(h.y * saturation * 2.0, 0.0, 1.0);
        c = hsv2rgb(h);
    }
    if (bleach > 0.001) {
        float lum = dot(c, vec3(0.299, 0.587, 0.114));
        c = mix(c, vec3(clamp(lum * 1.2 + 0.15, 0.0, 1.0)), bleach);
    }
    if (glow > 0.001) {
        vec3 blur;
        if (u_mode == 0) {
            blur = source(uv, 4.0);
        } else {
            float r = 0.02;
            blur = (source(uv + vec2(r, 0), 0.0) + source(uv - vec2(r, 0), 0.0)
                  + source(uv + vec2(0, r), 0.0) + source(uv - vec2(0, r), 0.0)) * 0.25;
        }
        c += max(blur - 0.6, 0.0) * glow * 2.5;
    }
    c = clamp(c, 0.0, 1.0);
    if (posterize > 0.001) {
        float levels = mix(256.0, 3.0, posterize);
        c = floor(c * levels) / (levels - 1.0);
    }
    if (solarize > 0.001) {
        float threshold = 1.0 - 0.8 * solarize;
        c = mix(c, 1.0 - c, step(threshold, c) * step(0.0001, c - threshold));
    }
    if (grain > 0.001) {
        float n = hash1(dot(gl_FragCoord.xy, vec2(1.0, 113.0)) + floor(t * 60.0) * 17.0);
        c += (n - 0.5) * grain * 0.35;
    }
    c = mix(c, vec3(1.0), flash) * brightness;
    frag = vec4(clamp(c, 0.0, 1.0), 1.0);
}
"""

UNIFORMS = {
    "brightness": "video.brightness", "hue_amount": "video.hue_amount", "hue": "video.hue",
    "key_hue": "key.hue", "saturation": "video.saturation", "wobble": "video.wobble",
    "melt": "video.melt", "shake": "video.shake", "zoom": "video.zoom", "bulge": "video.bulge",
    "rgb_shift": "video.rgb_shift", "slices": "video.slices", "glitch": "video.glitch",
    "posterize": "video.posterize", "solarize": "video.solarize", "bleach": "video.bleach",
    "glow": "video.glow", "grain": "video.grain", "flash": "video.flash", "speed": "video.speed",
}

SOFTWARE_RENDERERS = ("llvmpipe", "softpipe", "swiftshader", "microsoft basic", "gdi generic", "software")


def create_context():
    """A headless OpenGL 3.3 context: the platform default, then EGL (headless Linux)."""
    import moderngl

    errors = []
    for kwargs in ({}, {"backend": "egl"}):
        try:
            return moderngl.create_standalone_context(require=330, **kwargs)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{kwargs or 'default'}: {e}")
    raise RuntimeError("No OpenGL 3.3 context (" + "; ".join(errors) + ")")


def is_software(ctx) -> bool:
    renderer = ctx.info.get("GL_RENDERER", "").lower()
    return any(name in renderer for name in SOFTWARE_RENDERERS)


class GPURenderer:
    name = "gpu"

    def __init__(self, width: int, height: int, source: str, ctx=None):
        self.width, self.height = width, height
        self.ctx = ctx or create_context()
        self.info = self.ctx.info.get("GL_RENDERER", "?")
        self.mode = generated_mode(source) or 0
        image = (
            load_image(source, width, height) if self.mode == 0
            else np.zeros((2, 2, 3), dtype=np.uint8)
        )
        self.texture = self.ctx.texture((image.shape[1], image.shape[0]), 3, image.tobytes())
        self.texture.repeat_x = self.texture.repeat_y = True
        self.texture.build_mipmaps()  # Mip level 4 doubles as the glow blur
        self.program = self.ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
        quad = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4")
        self.vbo = self.ctx.buffer(quad.tobytes())
        self.vao = self.ctx.vertex_array(self.program, [(self.vbo, "2f", "in_pos")])
        self.fbo = self.ctx.simple_framebuffer((width, height), components=3)
        self._set("u_res", (float(width), float(height)))
        self._set("u_mode", self.mode)
        self._set("u_src", 0)

    def _set(self, name, value):
        if name in self.program:  # The GLSL compiler drops unused uniforms
            self.program[name].value = value

    def render(self, p: dict, t: float) -> bytes:
        self.fbo.use()
        self.texture.use(0)
        self._set("u_time", float(t))
        for uniform, control in UNIFORMS.items():
            self._set(uniform, float(p.get(control, 0.0)))
        self.vao.render(mode=self.ctx.TRIANGLE_STRIP)
        return self.fbo.read(components=3, alignment=1)

    def close(self):
        for obj in (self.vao, self.vbo, self.fbo, self.texture, self.program):
            obj.release()
        self.ctx.release()
