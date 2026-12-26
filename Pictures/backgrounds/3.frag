// The girl by the wall: hair in a light wind, a soft glow in the eyes.
// 3.mask.png, made for this picture: how freely the hair moves at a place.
uniform sampler2D mask;

const vec2 PX = 1.0 / vec2(2912.0, 1632.0);
const vec2 LEFT_EYE = vec2(1382.0, 364.0), RIGHT_EYE = vec2(1581.0, 362.5);  // pixels
const vec3 GLOW = vec3(0.62, 0.92, 1.0);

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

// Shift of the hair in pixels: a lean with the gust, a slow sway, a flutter of the tips.
vec2 wind(vec2 p) {
    float w = texture(mask, p * PX).r;
    if (w <= 0.0) return vec2(0.0);
    float gust = 0.35 + 0.65 * smoothstep(0.25, 0.75, noise(vec2(t * 0.22 - p.x * 0.0004, 7.0)));
    float own = 3.0 * noise(p / 230.0);  // locks do not swing together
    float far = length(p - vec2(1480.0, 250.0));
    float sway = sin(t * 1.5 - far * 0.008 + own);
    float flutter = sin(t * 4.1 - far * 0.032 + 2.0 * own);
    vec2 d = vec2(5.0 + 8.0 * sway + 3.0 * w * flutter, -2.0 + 3.5 * cos(t * 1.2 - far * 0.010 + own) + 2.0 * w * flutter);
    return w * gust * d;
}

// Light of one eye at p; c is the colour already there, so lashes and hair stay dark.
vec3 eye(vec2 p, vec2 at, vec3 c, float power) {
    vec2 d = p - at;
    float iris = 1.0 - smoothstep(0.75, 1.1, length(d / vec2(22.0, 13.5)));
    float paint = smoothstep(0.30, 0.50, dot(c, vec3(0.333)));
    float core = exp(-dot(d / vec2(13.0, 9.0), d / vec2(13.0, 9.0)));
    float halo = exp(-dot(d / vec2(46.0, 26.0), d / vec2(46.0, 26.0)));
    // a small spark that wanders over the iris and twinkles
    vec2 g = d - vec2(-6.0 + 2.0 * sin(t * 0.5), -4.5 + cos(t * 0.4));
    float spark = exp(-dot(g, g) / 7.0) * (0.55 + 0.45 * sin(t * 2.3 + at.x));
    return GLOW * power * (iris * paint * (0.22 + 0.30 * core) + 0.13 * halo) + vec3(0.55) * spark * iris * paint;
}

vec3 effect(vec2 uv) {
    vec2 p = uv / PX;
    vec3 col = texture(img, uv - wind(p) * PX).rgb;
    if (abs(p.y - 363.0) < 90.0 && abs(p.x - 1481.0) < 260.0) {
        float power = 0.75 + 0.25 * sin(t * 0.9) + 0.10 * sin(t * 2.1 + 1.0);
        vec3 light = eye(p, LEFT_EYE, col, power) + eye(p, RIGHT_EYE, col, power);
        col += light * (1.0 - col);
    }
    return col;
}
