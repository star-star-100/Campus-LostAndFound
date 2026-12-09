// COBE 0.6.5 and Phenomenon 1.6.0. MIT license notices in hall-globe-licenses.txt.

// desktop/release/preview3-navigation-tuned/.globe-build/vendor/phenomenon-local.ts
var positionMap = ["x", "y", "z"];
var Instance = class {
  gl;
  vertex;
  fragment;
  program;
  uniforms;
  geometry;
  attributes;
  attributeKeys;
  multiplier;
  modifiers;
  buffers;
  uniformMap;
  mode;
  onRender;
  /**
   * Create an instance.
   */
  constructor(props) {
    Object.assign(this, {
      uniforms: {},
      geometry: { vertices: [{ x: 0, y: 0, z: 0 }] },
      mode: 0,
      modifiers: {},
      attributes: [],
      multiplier: 1,
      buffers: []
    });
    Object.assign(this, props);
    this.prepareProgram();
    this.prepareUniforms();
    this.prepareAttributes();
  }
  /**
   * Compile a shader.
   */
  compileShader(type, source) {
    const shader = this.gl.createShader(type);
    this.gl.shaderSource(shader, source);
    this.gl.compileShader(shader);
    return shader;
  }
  /**
   * Create a program.
   */
  prepareProgram() {
    const { gl, vertex, fragment } = this;
    const program = gl.createProgram();
    gl.attachShader(program, this.compileShader(35633, vertex));
    gl.attachShader(program, this.compileShader(35632, fragment));
    gl.linkProgram(program);
    gl.useProgram(program);
    this.program = program;
  }
  /**
   * Create uniforms.
   */
  prepareUniforms() {
    const keys = Object.keys(this.uniforms);
    for (let i2 = 0; i2 < keys.length; i2 += 1) {
      const location = this.gl.getUniformLocation(this.program, keys[i2]);
      this.uniforms[keys[i2]].location = location;
    }
  }
  /**
   * Create buffer attributes.
   */
  prepareAttributes() {
    if (typeof this.geometry.vertices !== "undefined") {
      this.attributes.push({
        name: "aPosition",
        size: 3
      });
    }
    if (typeof this.geometry.normal !== "undefined") {
      this.attributes.push({
        name: "aNormal",
        size: 3
      });
    }
    this.attributeKeys = [];
    for (let i2 = 0; i2 < this.attributes.length; i2 += 1) {
      this.attributeKeys.push(this.attributes[i2].name);
      this.prepareAttribute(this.attributes[i2]);
    }
  }
  /**
   * Prepare a single attribute.
   */
  prepareAttribute(attribute) {
    const { geometry, multiplier } = this;
    const { vertices, normal } = geometry;
    const attributeBufferData = new Float32Array(multiplier * vertices.length * attribute.size);
    for (let j = 0; j < multiplier; j += 1) {
      const data = attribute.data && attribute.data(j, multiplier);
      let offset = j * vertices.length * attribute.size;
      for (let k2 = 0; k2 < vertices.length; k2 += 1) {
        for (let l2 = 0; l2 < attribute.size; l2 += 1) {
          const modifier = this.modifiers[attribute.name];
          if (typeof modifier !== "undefined") {
            attributeBufferData[offset] = modifier(data, k2, l2, this);
          } else if (attribute.name === "aPosition") {
            attributeBufferData[offset] = vertices[k2][positionMap[l2]];
          } else if (attribute.name === "aNormal") {
            attributeBufferData[offset] = normal[k2][positionMap[l2]];
          } else {
            attributeBufferData[offset] = data[l2];
          }
          offset += 1;
        }
      }
    }
    this.attributes[this.attributeKeys.indexOf(attribute.name)].data = attributeBufferData;
    this.prepareBuffer(this.attributes[this.attributeKeys.indexOf(attribute.name)]);
  }
  /**
   * Create a buffer with an attribute.
   */
  prepareBuffer(attribute) {
    const { data, name, size } = attribute;
    const buffer = this.gl.createBuffer();
    this.gl.bindBuffer(34962, buffer);
    this.gl.bufferData(34962, data, 35044);
    const location = this.gl.getAttribLocation(this.program, name);
    this.gl.enableVertexAttribArray(location);
    this.gl.vertexAttribPointer(location, size, 5126, false, 0, 0);
    this.buffers[this.attributeKeys.indexOf(attribute.name)] = { buffer, location, size };
  }
  /**
   * Render the instance.
   */
  render(renderUniforms) {
    const { uniforms, multiplier, gl } = this;
    gl.useProgram(this.program);
    for (let i2 = 0; i2 < this.buffers.length; i2 += 1) {
      const { location, buffer, size } = this.buffers[i2];
      gl.enableVertexAttribArray(location);
      gl.bindBuffer(34962, buffer);
      gl.vertexAttribPointer(location, size, 5126, false, 0, 0);
    }
    Object.keys(renderUniforms).forEach((key) => {
      uniforms[key].value = renderUniforms[key].value;
    });
    Object.keys(uniforms).forEach((key) => {
      const { type, location, value } = uniforms[key];
      this.uniformMap[type](location, value);
    });
    gl.drawArrays(this.mode, 0, multiplier * this.geometry.vertices.length);
    if (this.onRender) this.onRender(this);
  }
  /**
   * Destroy the instance.
   */
  destroy() {
    for (let i2 = 0; i2 < this.buffers.length; i2 += 1) {
      this.gl.deleteBuffer(this.buffers[i2].buffer);
    }
    this.gl.deleteProgram(this.program);
    this.gl = null;
  }
};
var Renderer = class {
  clearColor;
  onRender;
  onSetup;
  uniformMap;
  gl;
  canvas;
  devicePixelRatio;
  clip;
  instances;
  position;
  uniforms;
  shouldRender;
  resizeListener;
  /**
   * Create a renderer.
   */
  constructor(props) {
    const {
      canvas = document.querySelector("canvas"),
      context = {},
      contextType = "experimental-webgl",
      settings = {}
    } = props || {};
    const gl = canvas.getContext(
      contextType,
      Object.assign(
        {
          alpha: false,
          antialias: false
        },
        context
      )
    );
    Object.assign(this, {
      gl,
      canvas,
      uniforms: {},
      instances: /* @__PURE__ */ new Map(),
      shouldRender: true
    });
    Object.assign(this, {
      devicePixelRatio: 1,
      clearColor: [1, 1, 1, 1],
      position: { x: 0, y: 0, z: 2 },
      clip: [1e-3, 100]
    });
    Object.assign(this, settings);
    this.uniformMap = {
      float: (loc, val) => gl.uniform1f(loc, val),
      vec2: (loc, val) => gl.uniform2fv(loc, val),
      vec3: (loc, val) => gl.uniform3fv(loc, val),
      vec4: (loc, val) => gl.uniform4fv(loc, val),
      mat2: (loc, val) => gl.uniformMatrix2fv(loc, false, val),
      mat3: (loc, val) => gl.uniformMatrix3fv(loc, false, val),
      mat4: (loc, val) => gl.uniformMatrix4fv(loc, false, val)
    };
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LEQUAL);
    if (gl.getContextAttributes().alpha === false) {
      gl.clearColor(...this.clearColor);
      gl.clearDepth(1);
    }
    if (this.onSetup) this.onSetup(gl);
    this.resizeListener = () => this.resize();
    window.addEventListener("resize", this.resizeListener);
    this.resize();
    this.render();
  }
  /**
   * Handle resize events.
   */
  resize() {
    const { gl, canvas, devicePixelRatio, position } = this;
    canvas.width = canvas.clientWidth * devicePixelRatio;
    canvas.height = canvas.clientHeight * devicePixelRatio;
    const bufferWidth = gl.drawingBufferWidth;
    const bufferHeight = gl.drawingBufferHeight;
    const ratio = bufferWidth / bufferHeight;
    gl.viewport(0, 0, bufferWidth, bufferHeight);
    const angle = Math.tan(45 * 0.5 * (Math.PI / 180));
    const projectionMatrix = [
      0.5 / angle,
      0,
      0,
      0,
      0,
      0.5 * (ratio / angle),
      0,
      0,
      0,
      0,
      -(this.clip[1] + this.clip[0]) / (this.clip[1] - this.clip[0]),
      -1,
      0,
      0,
      -2 * this.clip[1] * (this.clip[0] / (this.clip[1] - this.clip[0])),
      0
    ];
    const viewMatrix = [
      1,
      0,
      0,
      0,
      0,
      1,
      0,
      0,
      0,
      0,
      1,
      0,
      0,
      0,
      0,
      1
    ];
    const modelMatrix = [
      1,
      0,
      0,
      0,
      0,
      1,
      0,
      0,
      0,
      0,
      1,
      0,
      position.x,
      position.y,
      (ratio < 1 ? 1 : ratio) * -position.z,
      1
    ];
    this.uniforms.uProjectionMatrix = {
      type: "mat4",
      value: projectionMatrix
    };
    this.uniforms.uViewMatrix = {
      type: "mat4",
      value: viewMatrix
    };
    this.uniforms.uModelMatrix = {
      type: "mat4",
      value: modelMatrix
    };
  }
  /**
   * Toggle the active state of the renderer.
   */
  toggle(shouldRender) {
    if (shouldRender === this.shouldRender) return;
    this.shouldRender = typeof shouldRender !== "undefined" ? shouldRender : !this.shouldRender;
    if (this.shouldRender) this.render();
  }
  /**
   * Render the total scene.
   */
  render() {
    this.gl.clear(16640);
    this.instances.forEach((instance) => {
      instance.render(this.uniforms);
    });
    if (this.onRender) this.onRender(this);
    if (this.shouldRender) requestAnimationFrame(() => this.render());
  }
  /**
   * Add an instance to the renderer.
   */
  add(key, settings) {
    if (typeof settings === "undefined") {
      settings = { uniforms: {} };
    }
    if (typeof settings.uniforms === "undefined") {
      settings.uniforms = {};
    }
    Object.assign(settings.uniforms, JSON.parse(JSON.stringify(this.uniforms)));
    Object.assign(settings, {
      gl: this.gl,
      uniformMap: this.uniformMap
    });
    const instance = new Instance(settings);
    this.instances.set(key, instance);
    return instance;
  }
  /**
   * Remove an instance from the renderer.
   */
  remove(key) {
    const instance = this.instances.get(key);
    if (typeof instance === "undefined") return;
    instance.destroy();
    this.instances.delete(key);
  }
  /**
   * Destroy the renderer and its instances.
   */
  destroy() {
    window.removeEventListener("resize", this.resizeListener);
    this.instances.forEach((instance, key) => {
      instance.destroy();
      this.instances.delete(key);
    });
    this.toggle(false);
  }
};
var phenomenon_local_default = Renderer;

// desktop/release/preview3-navigation-tuned/.globe-build/vendor/cobe-local.js
var C = "phi";
var U = "theta";
var r = "mapSamples";
var p = "mapBrightness";
var v = "baseColor";
var D = "markerColor";
var B = "glowColor";
var i = "markers";
var w = "diffuse";
var y = "devicePixelRatio";
var F = "dark";
var b = "offset";
var g = "scale";
var H = "opacity";
var K = "mapBaseBrightness";
var k = { [C]: "z", [U]: "A", [r]: "k", [p]: "D", [v]: "S", [D]: "T", [B]: "y", [w]: "E", [F]: "F", [b]: "x", [g]: "B", [H]: "U", [K]: "G" };
var { PI: M, sin: X, cos: f, sqrt: z, atan2: V, floor: A, max: J, pow: Q, log2: Z } = Math;
var Y = 2.23606797749979;
var q = 1.618033988749895;
var $ = 0.7202100452062783;
var l = 6.283185307179586;
var W = 3.8832220774509327;
var m = 0.618033988749895;
var tt = (E, n) => {
  let _ = [E[0], E[2], E[1]], c = 1 / n, a = J(2, A(Z(Y * n * M * (1 - _[2] * _[2])) * $)), t = Q(q, a) / Y, e = [A(t + 0.5), A(t * q + 0.5)], o = [(e[0] + 1) * m % 1 * l - W, (e[1] + 1) * m % 1 * l - W], L = [-2 * e[0], -2 * e[1]], S = [V(_[1], _[0]), _[2] - 1], s = o[0] * L[1] - L[0] * o[1], T = [A((L[1] * S[0] - o[1] * (S[1] * n + 1)) / s), A((-L[0] * S[0] + o[0] * (S[1] * n + 1)) / s)], R = M, O = [0, 0, 0];
  for (let N = 0; N < 4; N++) {
    let P = e[0] * (T[0] + N % 2) + e[1] * (T[1] + A(N * 0.5));
    if (P > n) continue;
    let d = P * m % 1 * l, u = 1 - 2 * P * c, I = z(1 - u * u), G = [f(d) * I, X(d) * I, u], h = z((_[0] - G[0]) ** 2 + (_[1] - G[1]) ** 2 + (_[2] - G[2]) ** 2);
    h < R && (R = h, O = G);
  }
  return [O[0], O[2], O[1]];
};
var x = (E, n) => [].concat(...E.map((_) => {
  let [c, a] = _.location;
  c = c * M / 180, a = a * M / 180 - M;
  let t = f(c), e = [-t * f(a), X(c), t * X(a)];
  return [...tt(e, n), _.size, ..._.color ? [..._.color, 1] : [0, 0, 0, 0]];
}), [0, 0, 0, 0, 0, 0, 0, 0]);
var _t = (E, n) => {
  let _ = (t, e, o) => ({ type: t, value: typeof n[e] == "undefined" ? o : n[e] }), c = E.getContext("webgl2") ? "webgl2" : E.getContext("webgl") ? "webgl" : "experimental-webgl", a = new phenomenon_local_default({ canvas: E, contextType: c, context: { alpha: true, stencil: false, antialias: true, depth: false, preserveDrawingBuffer: false, ...n.context }, settings: { [y]: n[y] || 1, onSetup: (t) => {
    let e = t.RGB, o = t.UNSIGNED_BYTE, L = t.TEXTURE_2D, S = t.createTexture();
    t.bindTexture(L, S), t.texImage2D(L, 0, e, 1, 1, 0, e, o, new Uint8Array([0, 0, 0, 0]));
    let s = new Image();
    s.onload = () => {
      t.bindTexture(L, S), t.texImage2D(L, 0, e, e, o, s), t.generateMipmap(L);
      let T = t.getParameter(t.CURRENT_PROGRAM), R = t.getUniformLocation(T, "H");
      t.texParameteri(L, t.TEXTURE_MIN_FILTER, t.NEAREST), t.texParameteri(L, t.TEXTURE_MAG_FILTER, t.NEAREST), t.uniform1i(R, 0);
    }, s.src = new URL("./hall-globe-map.png", import.meta.url).href;
  } } });
  return a.add("", { vertex: "attribute vec3 aPosition;uniform mat4 uProjectionMatrix;uniform mat4 uModelMatrix;uniform mat4 uViewMatrix;void main(){gl_Position=uProjectionMatrix*uModelMatrix*uViewMatrix*vec4(aPosition,1.);}", fragment: "precision highp float;uniform vec2 w,x;uniform vec3 S,T,y;uniform vec4 u[64*2];uniform float z,A,k,B,C,D,E,F,U,G;uniform sampler2D H;float I=1./k;mat3 J(float a,float b){float c=cos(a),d=cos(b),e=sin(a),f=sin(b);return mat3(d,f*e,-f*c,0.,c,e,f,d*-e,d*c);}vec3 K(vec3 c,out float v){c=c.xzy;float p=max(2.,floor(log2(2.236068*k*3.141593*(1.-c.z*c.z))*.72021));vec2 g=floor(pow(1.618034,p)/2.236068*vec2(1,1.618034)+.5),d=fract((g+1.)*.618034)*6.283185-3.883222,e=-2.*g,f=vec2(atan(c.y,c.x),c.z-1.),q=floor(vec2(e.y*f.x-d.y*(f.y*k+1.),-e.x*f.x+d.x*(f.y*k+1.))/(d.x*e.y-e.x*d.y));float n=3.141593;vec3 r;for(float h=0.;h<4.;h+=1.){vec2 s=vec2(mod(h,2.),floor(h*.5));float j=dot(g,q+s);if(j>k)continue;float a=j,b=0.;if(a>=524288.)a-=524288.,b+=.803894;if(a>=262144.)a-=262144.,b+=.901947;if(a>=131072.)a-=131072.,b+=.950973;if(a>=65536.)a-=65536.,b+=.475487;if(a>=32768.)a-=32768.,b+=.737743;if(a>=16384.)a-=16384.,b+=.868872;if(a>=8192.)a-=8192.,b+=.934436;if(a>=4096.)a-=4096.,b+=.467218;if(a>=2048.)a-=2048.,b+=.733609;if(a>=1024.)a-=1024.,b+=.866804;if(a>=512.)a-=512.,b+=.433402;if(a>=256.)a-=256.,b+=.216701;if(a>=128.)a-=128.,b+=.108351;if(a>=64.)a-=64.,b+=.554175;if(a>=32.)a-=32.,b+=.777088;if(a>=16.)a-=16.,b+=.888544;if(a>=8.)a-=8.,b+=.944272;if(a>=4.)a-=4.,b+=.472136;if(a>=2.)a-=2.,b+=.236068;if(a>=1.)a-=1.,b+=.618034;float l=fract(b)*6.283185,i=1.-2.*j*I,m=sqrt(1.-i*i);vec3 o=vec3(cos(l)*m,sin(l)*m,i);float t=length(c-o);if(t<n)n=t,r=o;}v=n;return r.xzy;}void main(){vec2 f=1./w,a=(gl_FragCoord.xy*f*2.-1.)/B-x*vec2(1,-1)*f;a.x*=w.x*f.y;float c=dot(a,a);vec4 t=vec4(0);float j=0.;int V=int(C);if(c<=.64){float b;vec4 e=vec4(0);vec3 v=vec3(0,0,1),l=normalize(vec3(a,sqrt(.64-c)));mat3 L=J(A,z);float g=dot(l,v);vec3 m=l*L,h=K(m,b);float n=asin(h.y),i=acos(-h.x/cos(n));i=h.z<0.?-i:i;float M=max(texture2D(H,vec2(i*.5/3.141593,-(n/3.141593+.5))).x,G),N=smoothstep(8e-3,0.,b),o=pow(g,E)*D,p=M*N*o,W=mix((1.-p)*pow(g,.4),p,F)+.1;e+=vec4(S*W,1.);float X=0.;for(int d=0;d<128;d+=2){if(d>=V)break;vec4 q=u[d],O=u[d+1];vec3 P=q.xyz;float r=q.w;vec3 Y=P-m;b=length(Y);if(b<r){float Q=r*.5,s=smoothstep(Q,0.,b);X+=s,e.xyz=O.w>.5?mix(e.xyz,O.xyz,s*o):mix(e.xyz,T,s*o);}}e.xyz+=pow(1.-g,4.)*y,t+=e*(1.+U)*.5,j=pow(dot(normalize(vec3(-a,sqrt(1.-c))),vec3(0,0,1)),4.)*smoothstep(0.,1.,.2/(c-.64));}else{float R=sqrt(.2/(c-.64));j=smoothstep(.5,1.,R/(R+1.));}gl_FragColor=t+vec4(j*y,j);}", uniforms: { w: { type: "vec2", value: [n.width, n.height] }, z: _("float", C), A: _("float", U), k: _("float", r), D: _("float", p), G: _("float", K), S: _("vec3", v), T: _("vec3", D), E: _("float", w), y: _("vec3", B), F: _("float", F), u: { type: "vec4", value: x(n[i], n[r]) }, C: { type: "float", value: n[i].length * 2 }, x: _("vec2", b, [0, 0]), B: _("float", g, 1), U: _("float", H, 1) }, mode: 4, geometry: { vertices: [{ x: -100, y: 100, z: 0 }, { x: -100, y: -100, z: 0 }, { x: 100, y: 100, z: 0 }, { x: 100, y: -100, z: 0 }, { x: -100, y: -100, z: 0 }, { x: 100, y: 100, z: 0 }] }, onRender: ({ uniforms: t }) => {
    let e = {};
    if (n.onRender) {
      e = n.onRender(e) || e;
      for (let o in k) e[o] !== void 0 && (t[k[o]].value = e[o]);
      if (e[i] !== void 0) {
        let o = e[r] !== void 0 ? e[r] : t["k"].value;
        t["u"].value = x(e[i], o), t["C"].value = e[i].length;
      }
      e.width && e.height && (t["w"].value = [e.width, e.height]), e[r] !== void 0 && (t["u"].value = x(e[i] || n[i], e[r]));
    }
  } }), a;
};
export {
  _t as default
};
