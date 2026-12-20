// Desenho 3D: malha por osso, paleta em textura 16x16 e leitura da cor sob o cursor (Model View 2, EX2 Plus).
// No EX2 as partes 0 a 2 (pele das juntas, unidades, vazia) vem antes das dos ossos: toda parte e o valor do alpha + 2.
// Evidencia: o osso 7 tem a parte 7 (24 poligonos) e as partes 8 e 9 (28 e 25) sao as outras maos; o osso 11 tem a 12 e as
// partes 13 e 14 (28 e 25). Os valores de mao dos 30 lutadores so vao de 0 a 3.
import { t } from "/i18n2.js";
export const PART_SHIFT = 2;
export const HANDS = [[7, 6], [11, 11]];          // osso da mao, base da malha (valores 1 a 3 -> base + valor)

const VS = `#version 300 es
layout(location=0) in vec3 pos; layout(location=1) in vec3 nrm; layout(location=2) in vec2 uv;
layout(location=3) in float pal; layout(location=4) in vec3 col;
uniform mat4 uBone, uView; out vec2 vUv; flat out float vPal; out vec3 vCol; out vec3 vN;
void main(){ vec4 w=uBone*vec4(pos,1.); gl_Position=uView*w; vUv=uv; vPal=pal; vCol=col; vN=mat3(uBone)*nrm; }`;

// uPass: 0 cores, 1 leitura de paleta e indice, 2 linhas do arame
const FS = `#version 300 es
precision highp float; precision highp int;
uniform sampler2D uPage, uPals, uOver; uniform vec3 uLight; uniform float uLit, uBlink; uniform int uPass, uUseOver;
in vec2 vUv; flat in float vPal; in vec3 vCol; in vec3 vN; out vec4 o;
void main(){
  vec3 c=vCol; int idx=0; int p=int(vPal+.5); float sel=0.;
  if(p<16){
    idx=int(texelFetch(uPage, ivec2(clamp(vUv,vec2(0.),vec2(255.))),0).r*255.+.5);
    vec4 t=texelFetch(uPals, ivec2(idx,p),0);
    if(t.a<.1) discard;
    c=t.rgb; sel=t.a<.9?1.:0.;
    if(uUseOver==1){                       // textura importada: alfa 255 = cor propria, 128 = transparente, 0 = usa a paleta
      vec4 q=texelFetch(uOver, ivec2(clamp(vUv,vec2(0.),vec2(255.))),0);
      if(q.a>.1){ if(q.a<.75) discard; c=q.rgb; sel=0.; }
    }
  }
  if(uPass==1){ o=vec4(float(p)/255.,float(idx)/255.,1.,1.); return; }
  if(uPass==2){ o=vec4(uBlink>.5?vec3(.95,.75,.3):vec3(.04,.05,.06),1.); return; }
  if(uLit>.5){ float d=dot(normalize(vN),uLight); c*=.6+.4*max(0.,d)+.08*max(0.,-d); }
  if(sel>.5) c=mix(c, dot(c,vec3(1.))>1.5?vec3(0.):vec3(1.), uBlink);
  o=vec4(c,1.); }`;

const IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];

export const mul = (a, b) => {                   // matrizes 4x4 por coluna
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++)
    o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
  return o;
};

// Rz * Ry * Rx com angulos de 4096 por volta, igual a 0x8019E440
export function boneMatrix(rx, ry, rz, t) {
  const k = Math.PI / 2048, sx = Math.sin(rx * k), cx = Math.cos(rx * k), sy = Math.sin(ry * k), cy = Math.cos(ry * k),
    sz = Math.sin(rz * k), cz = Math.cos(rz * k);
  return new Float32Array([cy * cz, sz * cy, -sy, 0, sx * sy * cz - sz * cx, sx * sy * sz + cx * cz, sx * cy, 0,
    sy * cx * cz + sx * sz, cx * sy * sz - sx * cz, cx * cy, 0, t[0], t[1], t[2], 1]);
}

export function skin(bones, pose, place = null) {   // pose: {pos, root, rot}; place: posicao no mundo
  const out = [];
  bones.forEach((b, i) => {
    const r = i * 3, t = i ? b.offset : pose.pos.map((v, k) => v + pose.root[k]);
    const m = i < 19 ? boneMatrix(pose.rot[r], pose.rot[r + 1], pose.rot[r + 2], t) : boneMatrix(0, 0, 0, t);
    out.push(i ? mul(out[b.parent], m) : place ? mul(place, m) : m);
  });
  return out;
}

// Panos que o jogo monta por codigo: faixas entre aneis de pontos [osso, x, y, z], 2 triangulos por gomo.
// A saia e empurrada para fora das coxas; no jogo quem faz isso e a fisica.
function clothVertices(cloth, matrices) {
  const at = ([bone, x, y, z]) => { const m = matrices[bone]; return [0, 1, 2].map(r => m[r] * x + m[4 + r] * y + m[8 + r] * z + m[12 + r]); };
  const legs = [[13, 14], [16, 17]].map(pair => pair.map(b => [...matrices[b].slice(12, 15)]));
  const push = p => {
    for (const [a, b] of legs) {
      const d = b.map((v, i) => v - a[i]), len = d.reduce((s, v) => s + v * v, 0);
      const t = Math.max(0, Math.min(1, d.reduce((s, v, i) => s + v * (p[i] - a[i]), 0) / len));
      const off = p.map((v, i) => v - a[i] - d[i] * t), n = Math.hypot(...off) || 1, r = 46 - 12 * t;
      if (n < r) p = p.map((v, i) => v + off[i] * (r / n - 1));
    }
    return p;
  };
  const out = [], [u0, v0, u1, v1] = cloth.uv;
  cloth.strips.forEach((strip, k) => {
    const [top, low] = strip.map((ring, n) => ring.map(p => cloth.push && k + n ? push(at(p)) : at(p)));
    const mid = [0, 1, 2].map(c => [...top, ...low].reduce((s, p) => s + p[c], 0) / (top.length * 2));
    top.forEach((a, i) => {
      const j = (i + 1) % top.length, b = top[j], c = low[i], d = low[j];
      const u = d.map((v, n) => v - a[n]), w = c.map((v, n) => v - b[n]);
      const cross = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
      const sign = cross.reduce((s, v, n) => s + v * ((a[n] + d[n]) / 2 - mid[n]), 0) < 0 ? -1 : 1, normal = cross.map(v => v * sign);
      for (const [p, tu, tv] of [[a, u0, v0], [b, u1, v0], [c, u0, v1], [b, u1, v0], [d, u1, v1], [c, u0, v1]])
        out.push(...p, ...normal, tu + .5, tv + .5, cloth.pal, 0, 0, 0);
    });
  });
  return out;
}

// Pele das juntas (parte 0 do EX2): poligonos cujos vertices seguem dois ossos; cada vertice e [osso, x, y, z, nx, ny, nz].
function skinVertices(skin, matrices) {
  const out = [];
  for (const [pal, uvs, verts] of skin) {
    const v = verts.map(([bone, x, y, z, nx, ny, nz]) => {
      const m = matrices[bone];
      return [0, 1, 2].map(r => m[r] * x + m[4 + r] * y + m[8 + r] * z + m[12 + r]).concat(
        [0, 1, 2].map(r => m[r] * nx + m[4 + r] * ny + m[8 + r] * nz));
    });
    for (const t of verts.length === 4 ? [[0, 1, 2], [1, 3, 2]] : [[0, 1, 2]])
      for (const i of t) out.push(...v[i], uvs[i][0] + .5, uvs[i][1] + .5, pal, 0, 0, 0);
  }
  return out;
}

export class Viewer {
  constructor(canvas) {
    this.canvas = canvas;
    const gl = this.gl = canvas.getContext("webgl2", { antialias: true, alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true });
    if (!gl) throw new Error(t("webgl"));
    const prog = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) {
      const s = gl.createShader(type);
      gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(prog, s);
    }
    gl.linkProgram(prog); gl.useProgram(prog);
    this.u = {};
    for (const n of ["uBone", "uView", "uPage", "uPals", "uLight", "uLit", "uBlink", "uPass", "uOver", "uUseOver"]) this.u[n] = gl.getUniformLocation(prog, n);
    gl.uniform1i(this.u.uPage, 0); gl.uniform1i(this.u.uPals, 1); gl.uniform1i(this.u.uOver, 2);
    this.page = this.texture();
    this.pals = [this.texture(), this.texture()];            // [editada, original]
    this.floor = { vao: gl.createVertexArray(), buf: gl.createBuffer() };
    this.cloth = { vao: gl.createVertexArray(), buf: gl.createBuffer() };
    this.over = this.texture(); this.hasOver = false;        // textura importada (so visual), RGBA do tamanho da pagina
    this.skin = { vao: gl.createVertexArray(), buf: gl.createBuffer(), count: 0 };
    this.vao = gl.createVertexArray(); this.vbo = gl.createBuffer(); this.ibo = gl.createBuffer();
    gl.enable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE);   // sem culling: no EX2 a ordem dos vertices nao concorda com a normal
    this.resetCamera();
    this.buildFloor();
  }

  texture() {
    const gl = this.gl, t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    for (const [k, v] of [["MIN_FILTER", gl.NEAREST], ["MAG_FILTER", gl.NEAREST], ["WRAP_S", gl.CLAMP_TO_EDGE], ["WRAP_T", gl.CLAMP_TO_EDGE]])
      gl.texParameteri(gl.TEXTURE_2D, gl["TEXTURE_" + k], v);
    return t;
  }

  resetCamera() { this.yaw = -0.5; this.pitch = 0.08; this.dist = 1500; this.pan = [0, 0]; this.follow = [0, 0, 0]; }

  layout(vao, buf, data) {
    const gl = this.gl;
    gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
    let off = 0;
    [3, 3, 2, 1, 3].forEach((n, i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 48, off); off += n * 4; });
  }

  buildFloor() {
    const d = [], n = 6, s = 100;
    for (let i = -n; i <= n; i++) for (const line of [[[i * s, 0, -n * s], [i * s, 0, n * s]], [[-n * s, 0, i * s], [n * s, 0, i * s]]])
      for (const p of line) d.push(...p, 0, 1, 0, 0, 0, 99, ...(i ? [.19, .2, .23] : [.32, .34, .39]));
    this.floor.count = d.length / 12;
    this.layout(this.floor.vao, this.floor.buf, d);
  }

  setModel(model) {
    const gl = this.gl, v = [], tri = [], line = [];
    this.model = model; this.skin.count = 0;
    this.ranges = model.parts.map(prims => {
      const t0 = tri.length, l0 = line.length;
      for (const [, uvs, pal, cols, verts, norms] of prims) {
        const b = v.length / 12, n = verts.length;
        for (let i = 0; i < n; i++) v.push(...verts[i], ...norms[i], ...(uvs[i] ? [uvs[i][0] + .5, uvs[i][1] + .5] : [0, 0]),
          pal === null ? 99 : pal, ...(cols[i] || [0, 0, 0]).map(c => c / 255));
        tri.push(b, b + 1, b + 2);
        if (n === 4) tri.push(b + 1, b + 3, b + 2);
        for (const [x, y] of n === 4 ? [[0, 1], [1, 3], [3, 2], [2, 0]] : [[0, 1], [1, 2], [2, 0]]) line.push(b + x, b + y);
      }
      return { t0, tn: tri.length - t0, l0, ln: line.length - l0 };
    });
    this.layout(this.vao, this.vbo, v);
    this.lineBase = tri.length;
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.ibo);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array([...tri, ...line]), gl.STATIC_DRAW);
  }

  setPage(tex) {
    const gl = this.gl;
    gl.bindTexture(gl.TEXTURE_2D, this.page); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, tex.width, tex.height, 0, gl.RED, gl.UNSIGNED_BYTE, tex.bytes);
  }

  setPalette(slot, rgba) {
    const gl = this.gl;
    gl.bindTexture(gl.TEXTURE_2D, this.pals[slot]);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, 16, 16, 0, gl.RGBA, gl.UNSIGNED_BYTE, rgba);
  }

  view(shift = 0) {                                // shift: deslocamento na tela, sem mudar a perspectiva
    const a = this.canvas.height / this.canvas.width, f = 3.2, near = 20, far = 12000;
    const proj = [f * a, 0, 0, 0, 0, f, 0, 0, -shift, 0, -(far + near) / (far - near), -1, 0, 0, -2 * far * near / (far - near), 0];
    const cy = Math.cos(this.yaw), sy = Math.sin(this.yaw), cp = Math.cos(this.pitch), sp = Math.sin(this.pitch);
    const rotY = [cy, 0, -sy, 0, 0, 1, 0, 0, sy, 0, cy, 0, 0, 0, 0, 1], rotX = [1, 0, 0, 0, 0, cp, sp, 0, 0, -sp, cp, 0, 0, 0, 0, 1];
    const flip = [1, 0, 0, 0, 0, -1, 0, 0, 0, 0, -1, 0, 0, -290, 0, 1];         // no PS1 o Y cresce para baixo
    const back = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, this.pan[0], this.pan[1], -this.dist, 1];
    const track = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -this.follow[0], -this.follow[1], -this.follow[2], 1];
    return mul(mul(proj, back), mul(rotX, mul(rotY, mul(flip, track))));
  }

  partOf(i, hands) {
    const bone = this.model.bones[i];
    if (bone.prop && !this.props) return null;    // peca de golpe (espada, mascara): so com "Peças de golpe"
    const k = HANDS.findIndex(h => h[0] === i);
    return k < 0 ? bone.part : hands[k] < 4 ? HANDS[k][1] + hands[k] : hands[k] + PART_SHIFT;
  }

  sides() {                                       // paleta e deslocamento de cada copia desenhada
    return this.last.compare ? [[1, -.5], [0, .5]] : [[0, 0]];
  }

  setOver(rgba, w, h) {                           // rgba nulo remove a importacao
    const gl = this.gl;
    this.hasOver = Boolean(rgba);
    if (!rgba) return;
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, this.over); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, rgba);
    gl.activeTexture(gl.TEXTURE0);
  }

  // opts: { transparent: fundo com alfa 0 e sem piso, size: [w, h] em pixels } para exportar imagens
  draw(args, opts = {}) {
    const { matrices, hands, mode, lit, blink, compare, props } = this.args = args;
    this.props = props;
    const gl = this.gl, c = this.canvas, dpr = window.devicePixelRatio || 1;
    const w = opts.size ? opts.size[0] : Math.max(1, Math.round(c.clientWidth * dpr)), h = opts.size ? opts.size[1] : Math.max(1, Math.round(c.clientHeight * dpr));
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    this.last = { matrices, hands, compare };
    if (this.model.cloth) {
      const v = clothVertices(this.model.cloth, matrices);
      this.cloth.count = v.length / 12; this.layout(this.cloth.vao, this.cloth.buf, v);
    }
    if (this.model.skin?.length) {
      const v = skinVertices(this.model.skin, matrices);
      this.skin.count = v.length / 12; this.layout(this.skin.vao, this.skin.buf, v);
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, w, h);
    if (opts.transparent) gl.clearColor(0, 0, 0, 0); else gl.clearColor(.087, .094, .11, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    // luz presa a camera, um pouco acima e a esquerda (em coordenadas do jogo)
    const dir = [-.45 * Math.cos(this.yaw) - Math.sin(this.yaw), -.6, -Math.cos(this.yaw) + .45 * Math.sin(this.yaw)], n = Math.hypot(...dir);
    gl.uniform3fv(this.u.uLight, dir.map(v => v / n));
    for (const [slot, shift] of this.sides()) {
      gl.uniformMatrix4fv(this.u.uView, false, this.view(shift));
      gl.uniform1i(this.u.uPass, 0); gl.uniform1f(this.u.uLit, 0);
      gl.uniformMatrix4fv(this.u.uBone, false, IDENTITY);
      if (!opts.transparent && (!compare || slot)) { gl.bindVertexArray(this.floor.vao); gl.drawArrays(gl.LINES, 0, this.floor.count); }
      gl.uniform1f(this.u.uLit, lit ? 1 : 0); gl.uniform1f(this.u.uBlink, blink);
      if (mode !== "wire") { gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1, 1); this.bodies(slot, false); gl.disable(gl.POLYGON_OFFSET_FILL); }
      if (mode !== "solid") { gl.uniform1i(this.u.uPass, 2); gl.uniform1f(this.u.uBlink, mode === "wire" ? 1 : 0); this.bodies(slot, true); }
    }
  }

  bodies(slot, lines) {
    const gl = this.gl, { matrices, hands } = this.last;
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.pals[slot]);
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, this.over);
    gl.uniform1i(this.u.uUseOver, slot === 0 && this.hasOver ? 1 : 0);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.page);
    gl.bindVertexArray(this.vao);
    matrices.forEach((m, i) => {
      const r = this.ranges[this.partOf(i, hands) ?? -1];
      if (!r) return;
      gl.uniformMatrix4fv(this.u.uBone, false, m);
      if (lines) gl.drawElements(gl.LINES, r.ln, gl.UNSIGNED_SHORT, (this.lineBase + r.l0) * 2);
      else gl.drawElements(gl.TRIANGLES, r.tn, gl.UNSIGNED_SHORT, r.t0 * 2);
    });
    if (this.skin.count) {                        // pele das juntas: vertices ja no mundo, como o pano
      gl.uniformMatrix4fv(this.u.uBone, false, IDENTITY); gl.bindVertexArray(this.skin.vao);
      if (lines) for (let i = 0; i < this.skin.count; i += 3) gl.drawArrays(gl.LINE_LOOP, i, 3);
      else gl.drawArrays(gl.TRIANGLES, 0, this.skin.count);
    }
    if (this.model.cloth) {
      gl.uniformMatrix4fv(this.u.uBone, false, IDENTITY); gl.bindVertexArray(this.cloth.vao);
      if (lines) for (let i = 0; i < this.cloth.count; i += 3) gl.drawArrays(gl.LINE_LOOP, i, 3);
      else gl.drawArrays(gl.TRIANGLES, 0, this.cloth.count);
    }
  }

  pick(x, y) {                                    // coordenadas CSS no canvas -> {pal, idx} ou null
    const gl = this.gl, w = this.canvas.width, h = this.canvas.height, k = w / this.canvas.clientWidth;
    const fb = gl.createFramebuffer(), tex = this.texture(), rb = gl.createRenderbuffer(), px = new Uint8Array(4);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.bindRenderbuffer(gl.RENDERBUFFER, rb); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, w, h);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rb);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.uniform1i(this.u.uPass, 1);
    for (const [slot, shift] of this.sides()) { gl.uniformMatrix4fv(this.u.uView, false, this.view(shift)); this.bodies(slot, false); }
    gl.readPixels(Math.floor(x * k), h - 1 - Math.floor(y * k), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.deleteFramebuffer(fb); gl.deleteTexture(tex); gl.deleteRenderbuffer(rb);
    return px[2] && px[0] < 16 ? { pal: px[0], idx: px[1] } : null;
  }
}
