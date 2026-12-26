// Waterfall: falling water, spray, drifting clouds, light from the sky, glints on the river.
// Coordinates are fractions of 2.jpg, measured on the picture.

float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
               mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

float fbm(vec2 p) {
    float s = 0.0, a = 0.5;
    for (int i = 0; i < 4; i++) {
        s += a * noise(p);
        p = p * 2.03 + 17.1;
        a *= 0.5;
    }
    return s / 0.9375;
}

// piecewise linear step between two points of an outline
float seg(float x, vec2 a, vec2 b) { return mix(a.y, b.y, clamp((x - a.x) / (b.x - a.x), 0.0, 1.0)); }

float ridge(float x) {
    if (x < 0.24) return seg(x, vec2(0.0, 0.300), vec2(0.24, 0.348));
    if (x < 0.34) return seg(x, vec2(0.24, 0.348), vec2(0.34, 0.327));
    if (x < 0.50) return seg(x, vec2(0.34, 0.327), vec2(0.50, 0.386));
    if (x < 0.57) return seg(x, vec2(0.50, 0.386), vec2(0.57, 0.380));
    if (x < 0.65) return seg(x, vec2(0.57, 0.380), vec2(0.65, 0.285));
    return seg(x, vec2(0.65, 0.285), vec2(1.0, 0.266));
}

float fallTop(float x) { return x < 0.534 ? 0.392 : seg(x, vec2(0.534, 0.392), vec2(0.566, 0.383)); }
float fallLeft(float y) { return seg(y, vec2(0.395, 0.4935), vec2(0.609, 0.4840)); }
float fallRight(float y) {
    if (y < 0.539) return seg(y, vec2(0.382, 0.5665), vec2(0.539, 0.5590));
    if (y < 0.564) return seg(y, vec2(0.539, 0.5590), vec2(0.564, 0.5485));
    if (y < 0.589) return seg(y, vec2(0.564, 0.5485), vec2(0.589, 0.5375));
    return seg(y, vec2(0.589, 0.5375), vec2(0.656, 0.5195));
}

// Move the picture itself: two copies slide along and fade into each other, so it never jumps.
// a and b are the places the copies are taken from, w is the share of b.
vec3 blend(vec2 uv, vec2 a, vec2 b, float w) {
    vec3 mean = textureLod(img, uv, 5.0).rgb;
    vec3 c = mix(texture(img, a).rgb, texture(img, b).rgb, w);
    return mean + (c - mean) / sqrt(w * w + (1.0 - w) * (1.0 - w));  // keep the contrast of one copy
}

vec3 effect(vec2 uv) {
    vec3 col = texture(img, uv).rgb;
    float x = uv.x, y = uv.y;
    float sky = smoothstep(0.0, 0.07, ridge(x) - y);

    // clouds
    vec2 ph = fract(vec2(t / 14.0, t / 14.0 + 0.5));
    vec3 clouds = blend(uv, uv - vec2(0.03 * ph.x, 0.0), uv - vec2(0.03 * ph.y, 0.0), abs(1.0 - 2.0 * ph.x));
    col = mix(col, clouds, sky);

    // water
    float fall = smoothstep(0.0, 0.002, x - fallLeft(y)) * smoothstep(0.0, 0.002, fallRight(y) - x)
               * smoothstep(0.0, 0.006, y - fallTop(x)) * (1.0 - smoothstep(0.600, 0.645, y));
    // the water speeds up on its way down, so the edge itself stays in place
    float drop = max(y - fallTop(x), 0.0);
    ph = fract(vec2(0.0, 0.5) + t / 1.1 + noise(vec2(x * 22.0, 3.0)));
    vec2 up = drop * (1.0 - exp(-0.42 * ph));
    vec3 water = blend(uv, uv + vec2(0.043, -1.0) * up.x, uv + vec2(0.043, -1.0) * up.y, abs(1.0 - 2.0 * ph.x));
    float streak = fbm(vec2((x + y * 0.043) * 620.0, sqrt(drop + 0.004) * 26.0 - t * 2.6));
    float wet = smoothstep(0.18, 0.5, dot(water, vec3(0.33)));
    water *= 1.0 + wet * 0.55 * (streak - 0.5);
    col = mix(col, water, fall);

    // spray at the foot of the fall
    vec2 d = (uv - vec2(0.497, 0.632)) / vec2(0.036, 0.034);
    float spray = exp(-dot(d, d)) * (1.0 - smoothstep(0.648, 0.660, y));
    if (spray > 0.01) {
        float puff = fbm(vec2(x * 60.0 + t * 0.10, y * 45.0 + t * 0.35) + fbm(uv * 40.0 - t * 0.12));
        col = mix(col, vec3(0.55, 0.68, 0.74), spray * smoothstep(0.30, 0.85, puff) * 0.42);
    }

    // sunlight through the clouds: soft rays turning slowly around the bright gap
    vec2 r = (uv - vec2(0.455, 0.04)) * vec2(1.78, 1.0);
    float ang = atan(r.x, r.y), len = length(r);
    float ray = noise(vec2(ang * 9.0 + t * 0.06, t * 0.05)) * 0.6 + noise(vec2(ang * 23.0 - t * 0.09, 7.0 + t * 0.07)) * 0.4;
    float cone = smoothstep(1.25, 0.2, abs(ang)) * smoothstep(0.05, 0.22, len) * smoothstep(0.95, 0.25, len);
    col *= 1.0 + cone * 0.38 * (ray - 0.45);
    col += cone * vec3(0.55, 0.68, 0.85) * 0.055 * smoothstep(0.5, 0.95, ray);

    // cloud shadows over the hills and the meadow
    float shade = fbm(vec2(x * 3.2 - t * 0.035, y * 5.0 + t * 0.008));
    col *= 1.0 + (1.0 - sky) * (1.0 - fall) * 0.42 * (shade - 0.5);

    // river, found by its blue colour
    if (x < 0.36 && y > 0.655 && y < 0.75) {
        vec3 c = textureLod(img, uv, 2.0).rgb;
        float river = smoothstep(1.15, 1.5, c.b / max(c.r, 0.02)) * smoothstep(1.02, 1.2, c.b / max(c.g, 0.02))
                    * smoothstep(0.0, 0.004, y - seg(x, vec2(0.0, 0.698), vec2(0.32, 0.680))) * smoothstep(0.36, 0.30, x);
        float wave = noise(vec2(x * 260.0 + t * 0.9, y * 1500.0 - t * 0.7)) * noise(vec2(x * 420.0 - t * 1.3, y * 1100.0 + t * 1.1));
        col += river * vec3(0.55, 0.75, 1.0) * (0.16 * (wave - 0.25) + 0.38 * smoothstep(0.50, 0.95, wave));
    }
    return col;
}
