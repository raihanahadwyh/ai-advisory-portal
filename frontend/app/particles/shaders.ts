// All movement happens on the graphics card. Every particle carries its four target positions, and the shader
// mixes the two that matter now. A line runs the same code for both of its ends, so links stay attached.
const movement = /* glsl */ `
uniform float uTime;
uniform vec4 uFrom;     // which target the particles leave: field, network, dispersed, robot
uniform vec4 uTo;       // which target they move to
uniform float uProgress;
uniform vec3 uRobot;    // the robot's x, y and scale
uniform float uTurn;    // the robot's slow turn
uniform vec3 uPointer;  // x, y, strength
uniform vec4 uQuiet;    // centre and half size of the text, in screen units from -1 to 1

vec3 robotPlace(vec3 p) {
  float c = cos(uTurn), s = sin(uTurn);
  return vec3(p.x * c + p.z * s, p.y, p.z * c - p.x * s) * uRobot.z + vec3(uRobot.xy, 0.0);
}
// Each particle sets off at its own moment, which makes a change feel organic instead of mechanical.
float travelled(float delay) {
  float t = clamp(uProgress * 1.7 - delay * 0.7, 0.0, 1.0);
  return t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
}
vec3 place(vec3 field, vec3 network, vec3 dispersed, vec3 robot, vec4 traits) {
  float phase = traits.y;
  vec3 own = vec3(sin(uTime * 0.23 + phase), cos(uTime * 0.19 + phase * 1.7), sin(uTime * 0.16 + phase * 2.3));
  vec3 wave = vec3(
    sin(network.y * 0.42 + uTime * 0.19) + 0.5 * sin(network.z * 0.71 - uTime * 0.13),
    sin(network.x * 0.36 - uTime * 0.21) + 0.5 * sin(network.z * 0.53 + uTime * 0.17),
    sin(network.x * 0.31 + uTime * 0.14));
  vec3 a = field + own * 0.55;                    // independent
  vec3 b = network + wave * 0.38;                 // together
  vec3 c = dispersed + own * 0.7;
  vec3 d = mix(field * 1.15 + own * 0.5, robotPlace(robot) + own * 0.012, traits.z); // nearly still
  mat4 all = mat4(vec4(a, 0.0), vec4(b, 0.0), vec4(c, 0.0), vec4(d, 0.0));
  float t = travelled(traits.x);
  vec3 p = mix((all * uFrom).xyz, (all * uTo).xyz, t);
  float flight = sin(3.14159 * t);
  p += vec3(sin(phase + t * 3.0), cos(phase * 1.3 + t * 2.6), sin(phase * 0.7)) * flight * 0.55; // a curved path
  vec2 away = p.xy - uPointer.xy;
  p.xy += away * exp(-dot(away, away) * 0.22) * uPointer.z * (1.0 - 0.75 * uTo.w * t);
  return p;
}
float depth(float z) { return smoothstep(24.0, 9.0, z); }
// Particles behind the headline and buttons are dimmed, so the text is always easy to read.
float quiet(vec4 clip) {
  vec2 d = abs((clip.xy / clip.w - uQuiet.xy) / uQuiet.zw);
  float r = pow(pow(d.x, 4.0) + pow(d.y, 4.0), 0.25);
  return mix(0.1, 1.0, smoothstep(1.15, 1.6, r));
}
`
const targets = /* glsl */ `
attribute vec3 aNetwork;
attribute vec3 aDispersed;
attribute vec3 aRobot;
attribute vec4 aTraits; // delay, phase, part of the robot, brightness there
`

export const pointVertex = /* glsl */ `
${movement}
${targets}
uniform float uScale;
uniform vec3 uWhite;
uniform vec3 uLavender;
uniform vec3 uPurple;
attribute vec3 aLook; // size, tone, lavender in the robot
varying vec3 vColour;
varying float vAlpha;
void main() {
  vec4 view = modelViewMatrix * vec4(place(position, aNetwork, aDispersed, aRobot, aTraits), 1.0);
  gl_Position = projectionMatrix * view;
  float t = travelled(aTraits.x);
  float robot = mix(uFrom.w, uTo.w, t);
  float size = mix(aLook.x, 0.034 * uRobot.z + 0.006, robot * aTraits.z) * uScale / -view.z;
  gl_PointSize = clamp(size, 1.4, 24.0);

  vec3 usual = aLook.y < 0.5 ? uWhite : aLook.y < 1.5 ? uLavender : uPurple;
  vColour = mix(usual, mix(uWhite, mix(uLavender, uPurple, 0.5), aLook.z), robot * aTraits.z);
  vColour = mix(vColour, uLavender, 0.3 * sin(3.14159 * t) * step(0.6, fract(aTraits.y))); // a little light while travelling

  float twinkle = 0.8 + 0.2 * sin(aTraits.y * 3.0 + uTime * 0.6);
  float light = mix(0.62 * twinkle, mix(0.62 * twinkle, 0.12 + 1.1 * aTraits.w * (1.0 - 0.62 * aLook.z), aTraits.z), robot);
  float far = mix(depth(-view.z), 1.0, robot * aTraits.z);
  vAlpha = far * light * min(1.0, size) * quiet(gl_Position);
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
  gl_FragColor = vec4(vColour, soft * vAlpha * 1.35);
}
`

export const lineVertex = /* glsl */ `
${movement}
${targets}
uniform float uReach;
attribute vec3 aOtherField; // the same values for the particle at the far end
attribute vec3 aOtherNetwork;
attribute vec3 aOtherDispersed;
attribute vec3 aOtherRobot;
attribute vec4 aOtherTraits;
attribute vec2 aLink; // 0 at one end and 1 at the other; then the start of its signal, or under 0 for none
varying float vAlong;
varying float vFlow;
varying float vAlpha;
void main() {
  vec3 here = place(position, aNetwork, aDispersed, aRobot, aTraits);
  vec3 there = place(aOtherField, aOtherNetwork, aOtherDispersed, aOtherRobot, aOtherTraits);
  vec4 view = modelViewMatrix * vec4(here, 1.0);
  gl_Position = projectionMatrix * view;
  vAlpha = depth(-view.z) * (1.0 - smoothstep(0.6, 1.7, distance(here, there) / uReach)) * quiet(gl_Position);
  vAlong = aLink.x;
  vFlow = aLink.y;
}
`
export const lineFragment = /* glsl */ `
uniform float uTime;
uniform float uLinks;
uniform float uOpacity;
uniform vec3 uWhite;
uniform vec3 uLavender;
varying float vAlong;
varying float vFlow;
varying float vAlpha;
void main() {
  // A pulse of lavender light passes along some links now and then.
  float at = fract(uTime * 0.12 + vFlow) * 3.0 - 0.5;
  float pulse = step(0.0, vFlow) * exp(-pow((vAlong - at) * 3.5, 2.0));
  gl_FragColor = vec4(mix(uWhite * 0.8, uLavender, pulse), vAlpha * uLinks * (uOpacity + pulse * 0.6));
}
`
