// All movement happens on the graphics card. A line uses the same movement as the particles at its ends,
// so links stay attached without sending new positions each frame.
const movement = /* glsl */ `
uniform float uTime;
uniform float uRange;
uniform vec3 uPointer; // x, y, strength

// Nearby points move almost together, because the waves are much wider than the links.
vec3 drift(vec3 p) {
  vec3 wave = vec3(
    sin(p.y * 0.42 + uTime * 0.19) + 0.5 * sin(p.z * 0.71 - uTime * 0.13),
    sin(p.x * 0.36 - uTime * 0.16) + 0.5 * sin(p.z * 0.53 + uTime * 0.21),
    sin(p.x * 0.31 + p.y * 0.27 + uTime * 0.14)
  );
  p += wave * uRange;
  vec2 away = p.xy - uPointer.xy;
  p.xy += away * exp(-dot(away, away) * 0.22) * uPointer.z;
  return p;
}
// Regions slowly brighten and fade, which reads as a change in density.
float breathe(vec3 p) { return 0.78 + 0.22 * sin(p.x * 0.4 + p.z * 0.6 + uTime * 0.24); }
float depth(float z) { return smoothstep(23.0, 9.0, z); }
`

export const pointVertex = /* glsl */ `
${movement}
uniform float uScale;
uniform vec3 uPrimary;
uniform vec3 uSecondary;
uniform vec3 uHighlight;
attribute float aSize;
attribute float aTone;
attribute float aPhase;
varying vec3 vColour;
varying float vAlpha;
void main() {
  vec4 view = modelViewMatrix * vec4(drift(position), 1.0);
  gl_Position = projectionMatrix * view;
  float size = aSize * uScale / -view.z;
  gl_PointSize = clamp(size, 1.0, 26.0);
  vColour = aTone < 0.5 ? uPrimary : aTone < 1.5 ? uSecondary : uHighlight;
  float twinkle = 0.86 + 0.14 * sin(aPhase + uTime * 0.5);
  vAlpha = depth(-view.z) * breathe(position) * twinkle * min(1.0, size) * 1.05;
}
`
export const pointFragment = /* glsl */ `
varying vec3 vColour;
varying float vAlpha;
void main() {
  float edge = length(gl_PointCoord - 0.5) * 2.0;
  float soft = smoothstep(1.0, 0.0, edge); // a bright centre with a gentle halo
  soft *= soft;
  if (soft < 0.01) discard;
  gl_FragColor = vec4(vColour, soft * vAlpha);
}
`

export const lineVertex = /* glsl */ `
${movement}
uniform float uReach;
attribute vec3 aOther; // the particle at the far end
attribute float aEnd;  // 0 at one end, 1 at the other
attribute float aFlow; // under 0: no signal travels this link
varying float vAlong;
varying float vFlow;
varying float vAlpha;
void main() {
  vec3 here = drift(position);
  vec4 view = modelViewMatrix * vec4(here, 1.0);
  gl_Position = projectionMatrix * view;
  float stretch = distance(here, drift(aOther)) / uReach;
  vAlpha = depth(-view.z) * breathe(position) * (1.0 - smoothstep(0.55, 1.25, stretch));
  vAlong = aEnd;
  vFlow = aFlow;
}
`
export const lineFragment = /* glsl */ `
uniform float uTime;
uniform float uOpacity;
uniform vec3 uConnection;
uniform vec3 uHighlight;
varying float vAlong;
varying float vFlow;
varying float vAlpha;
void main() {
  // A faint signal passes along some links now and then: information moving through the network.
  float place = fract(uTime * 0.11 + vFlow) * 3.0 - 0.5;
  float signal = step(0.0, vFlow) * exp(-pow((vAlong - place) * 4.0, 2.0));
  gl_FragColor = vec4(mix(uConnection, uHighlight, signal * 0.75), vAlpha * (uOpacity + signal * 0.4));
}
`
