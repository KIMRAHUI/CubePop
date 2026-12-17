// CubePop 패키징 부티크 — 장면, 카메라, 렌더러, 조작 요소, 조명과 바닥
// src/viewers/templates.py에서 하나의 <script type="module">로 합쳐집니다

import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';

const CFG = {{cfg_json}};
const container = document.getElementById('canvas-wrap');

const scene = new THREE.Scene();
scene.background = new THREE.Color(CFG.studio_bg || '#F6F3ED');

const initW = Math.max(1, container.clientWidth);
const initH = Math.max(1, container.clientHeight);
const camera = new THREE.PerspectiveCamera(
  34,
  initW / initH,
  0.1,
  100
);
const defaultCamPos = (CFG.product_type === 'tin')
  ? new THREE.Vector3(2.2, 3.3, 3.8)
  : (CFG.product_type === 'spray' || CFG.product_type === 'cup')
    ? new THREE.Vector3(0.75, 2.25, 6.0)
    : new THREE.Vector3(3.05, 2.35, 4.75);
const frontCamPos = (CFG.product_type === 'tin')
  ? new THREE.Vector3(0.0, 2.8, 4.2)
  : (CFG.product_type === 'spray' || CFG.product_type === 'cup')
    ? new THREE.Vector3(0.0, 1.85, 6.1)
    : new THREE.Vector3(0.0, 1.6, 5.4);
camera.position.copy(defaultCamPos);

const renderer = new THREE.WebGLRenderer({
  antialias: true,
  preserveDrawingBuffer: true,
  alpha: false
});
renderer.setSize(initW, initH);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.06;
container.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.055;
controls.autoRotate = Boolean(CFG.auto_rotate);
controls.autoRotateSpeed = 1.25;
controls.minDistance = 2.2;
controls.maxDistance = 12;

// 오트 쿠튀르 스튜디오 조명(따뜻한 키 라이트, 차가운 소프트 필 라이트, 선명한 림 라이트)
const hemi = new THREE.HemisphereLight(0xfffdf9, 0xd8d2c7, 1.15);
hemi.position.set(0, 10, 0);
scene.add(hemi);

const keyLight = new THREE.DirectionalLight(0xfffaf2, 1.65);
keyLight.position.set(4.5, 7.5, 5.2);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(1024, 1024);
keyLight.shadow.bias = -0.0005;
scene.add(keyLight);

const fillLight = new THREE.DirectionalLight(0xf3f5fa, 0.72);
fillLight.position.set(-5.2, 3.2, 2.5);
scene.add(fillLight);

const rimLight = new THREE.DirectionalLight(0xffffff, 0.9);
rimLight.position.set(0, 4.5, -6.2);
scene.add(rimLight);

// 부드러운 건축 그림자 바닥
const floorGeo = new THREE.PlaneGeometry(30, 30);
const floorMat = new THREE.ShadowMaterial({ opacity: 0.13 });
const floor = new THREE.Mesh(floorGeo, floorMat);
floor.rotation.x = -Math.PI / 2;
floor.receiveShadow = true;
scene.add(floor);

