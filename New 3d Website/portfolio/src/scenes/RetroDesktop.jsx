import React, { Suspense, useRef, useState } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import {
  OrbitControls,
  Environment,
  ContactShadows,
  Float,
  Text3D,
  Center,
  useHelper,
  PerspectiveCamera,
} from '@react-three/drei'
import { EffectComposer, Bloom, Vignette, ChromaticAberration } from '@react-three/postprocessing'
import * as THREE from 'three'

// ============================================================
// RETRO-FUTURISTIC DESK SCENE
// This is the scaffold — each interactive object will be
// built out as its own component in /components/desk/
// ============================================================

// Warm tungsten point light that flickers slightly
function DeskLamp({ position = [0.8, 1.5, -0.3] }) {
  const lightRef = useRef()

  useFrame((state) => {
    if (lightRef.current) {
      // Subtle warm flicker like an incandescent bulb
      lightRef.current.intensity = 2 + Math.sin(state.clock.elapsedTime * 8) * 0.05
    }
  })

  return (
    <group position={position}>
      {/* Lamp shade (cone) */}
      <mesh position={[0, 0.3, 0]} rotation={[Math.PI, 0, 0]}>
        <coneGeometry args={[0.25, 0.3, 16, 1, true]} />
        <meshStandardMaterial
          color="#d4a574"
          side={THREE.DoubleSide}
          transparent
          opacity={0.85}
          emissive="#d4a574"
          emissiveIntensity={0.1}
        />
      </mesh>
      {/* Lamp arm */}
      <mesh position={[0, 0, 0]}>
        <cylinderGeometry args={[0.02, 0.02, 0.8]} />
        <meshStandardMaterial color="#8B7355" metalness={0.8} roughness={0.3} />
      </mesh>
      {/* Light source */}
      <pointLight
        ref={lightRef}
        color="#ffb87a"
        intensity={2}
        distance={5}
        decay={2}
        castShadow
      />
    </group>
  )
}

// The desk surface — mid-century walnut with brass trim
function Desk() {
  return (
    <group position={[0, 0, 0]}>
      {/* Desk top surface */}
      <mesh position={[0, 0.75, 0]} castShadow receiveShadow>
        <boxGeometry args={[2.4, 0.06, 1.2]} />
        <meshStandardMaterial
          color="#5c3d2e"
          roughness={0.4}
          metalness={0.05}
        />
      </mesh>
      {/* Brass edge trim */}
      <mesh position={[0, 0.78, -0.58]}>
        <boxGeometry args={[2.4, 0.02, 0.02]} />
        <meshStandardMaterial color="#d4a574" metalness={0.9} roughness={0.15} />
      </mesh>
      {/* Legs */}
      {[[-1.1, 0, -0.5], [1.1, 0, -0.5], [-1.1, 0, 0.5], [1.1, 0, 0.5]].map((pos, i) => (
        <mesh key={i} position={[pos[0], 0.375, pos[2]]} castShadow>
          <cylinderGeometry args={[0.03, 0.04, 0.75]} />
          <meshStandardMaterial color="#8B7355" metalness={0.7} roughness={0.3} />
        </mesh>
      ))}
    </group>
  )
}

// Placeholder CRT Monitor — will be replaced with interactive version
function CRTMonitor({ position = [0, 0.78, -0.3] }) {
  const [hovered, setHovered] = useState(false)
  const screenRef = useRef()

  useFrame((state) => {
    if (screenRef.current) {
      // Subtle CRT flicker
      screenRef.current.emissiveIntensity = 0.4 + Math.sin(state.clock.elapsedTime * 60) * 0.02
    }
  })

  return (
    <group position={position}>
      {/* Monitor housing — chunky retro CRT shape */}
      <mesh castShadow>
        <boxGeometry args={[0.65, 0.5, 0.5]} />
        <meshStandardMaterial
          color="#4a4a4a"
          roughness={0.6}
          metalness={0.2}
        />
      </mesh>
      {/* Screen */}
      <mesh
        ref={screenRef}
        position={[0, 0.02, 0.251]}
        onPointerOver={() => setHovered(true)}
        onPointerOut={() => setHovered(false)}
      >
        <planeGeometry args={[0.5, 0.38]} />
        <meshStandardMaterial
          color={hovered ? '#1a3a1a' : '#0a1a0a'}
          emissive={hovered ? '#44ff44' : '#33ff33'}
          emissiveIntensity={0.4}
        />
      </mesh>
      {/* Screen text — placeholder */}
      <mesh position={[0, 0.02, 0.253]}>
        <planeGeometry args={[0.45, 0.33]} />
        <meshBasicMaterial transparent opacity={0}>
          {/* This will be replaced with a texture/HTML overlay for actual content */}
        </meshBasicMaterial>
      </mesh>
      {/* Monitor base/stand */}
      <mesh position={[0, -0.3, 0]} castShadow>
        <boxGeometry args={[0.3, 0.08, 0.3]} />
        <meshStandardMaterial color="#4a4a4a" roughness={0.6} metalness={0.2} />
      </mesh>
      {/* Control knobs */}
      {[0.2, 0.1, 0].map((x, i) => (
        <mesh key={i} position={[x, -0.22, 0.251]}>
          <cylinderGeometry args={[0.02, 0.02, 0.01, 16]} rotation={[Math.PI / 2, 0, 0]} />
          <meshStandardMaterial color="#d4a574" metalness={0.9} roughness={0.15} />
        </mesh>
      ))}
    </group>
  )
}

// Stack of books — will be clickable portfolio pieces
function BookStack({ position = [-0.9, 0.78, -0.2] }) {
  const colors = ['#8B2500', '#2F4F4F', '#4B0082']
  return (
    <group position={position}>
      {colors.map((color, i) => (
        <mesh key={i} position={[0, i * 0.05, 0]} castShadow>
          <boxGeometry args={[0.2, 0.04, 0.15]} />
          <meshStandardMaterial color={color} roughness={0.7} />
        </mesh>
      ))}
    </group>
  )
}

// Rotary phone — decorative for now
function RotaryPhone({ position = [0.85, 0.78, 0.2] }) {
  return (
    <group position={position} scale={0.12}>
      {/* Base */}
      <mesh castShadow>
        <boxGeometry args={[2, 0.6, 1.5]} />
        <meshStandardMaterial color="#1a1a1a" roughness={0.3} metalness={0.1} />
      </mesh>
      {/* Dial */}
      <mesh position={[0, 0.35, 0.1]} rotation={[-0.3, 0, 0]}>
        <cylinderGeometry args={[0.6, 0.6, 0.08, 32]} />
        <meshStandardMaterial color="#2a2a2a" roughness={0.4} metalness={0.3} />
      </mesh>
      {/* Handset cradle */}
      <mesh position={[0, 0.5, -0.3]}>
        <boxGeometry args={[1.8, 0.15, 0.3]} />
        <meshStandardMaterial color="#1a1a1a" roughness={0.3} />
      </mesh>
    </group>
  )
}

// Floor
function Floor() {
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
      <planeGeometry args={[10, 10]} />
      <meshStandardMaterial color="#1a1510" roughness={0.8} />
    </mesh>
  )
}

// Wall behind desk
function Wall() {
  return (
    <mesh position={[0, 2, -1.5]} receiveShadow>
      <planeGeometry args={[6, 4]} />
      <meshStandardMaterial color="#2d2520" roughness={0.9} />
    </mesh>
  )
}

// Main scene component
function Scene() {
  return (
    <>
      {/* Camera */}
      <PerspectiveCamera makeDefault position={[0, 1.8, 2.5]} fov={50} />

      {/* Lighting */}
      <ambientLight intensity={0.15} color="#ffb87a" />
      <DeskLamp />

      {/* Subtle blue fill from "window" off-screen */}
      <directionalLight
        position={[-3, 3, 2]}
        intensity={0.3}
        color="#6688aa"
      />

      {/* Scene objects */}
      <Desk />
      <CRTMonitor />
      <BookStack />
      <RotaryPhone />
      <Floor />
      <Wall />

      {/* Contact shadows for grounding */}
      <ContactShadows
        position={[0, 0.001, 0]}
        scale={8}
        blur={2}
        far={4}
        opacity={0.5}
        color="#000000"
      />

      {/* Camera controls */}
      <OrbitControls
        enableZoom={true}
        enablePan={false}
        minPolarAngle={Math.PI / 6}
        maxPolarAngle={Math.PI / 2.2}
        minDistance={1.5}
        maxDistance={4}
        target={[0, 0.9, -0.1]}
      />
    </>
  )
}

// Loading screen
function LoadingScreen() {
  return (
    <div className="fixed inset-0 bg-retro-midnight flex items-center justify-center z-50">
      <div className="text-center">
        <div className="text-retro-crt font-mono text-sm tracking-widest animate-pulse mb-4">
          INITIALIZING DISPLAY...
        </div>
        <div className="w-48 h-1 bg-retro-slate rounded overflow-hidden">
          <div className="h-full bg-retro-crt animate-[loading_2s_ease-in-out_infinite]" />
        </div>
      </div>
    </div>
  )
}

// Main export
export default function RetroDesktop() {
  const [loaded, setLoaded] = useState(false)

  return (
    <div className="w-screen h-screen bg-retro-midnight relative">
      {/* CRT scanline overlay */}
      <div className="crt-overlay" />
      <div className="vignette" />

      {!loaded && <LoadingScreen />}

      {/* Navigation overlay */}
      <nav className="fixed top-0 left-0 right-0 z-40 p-4">
        <div className="flex justify-between items-center max-w-6xl mx-auto">
          <span className="font-mono text-retro-brass text-sm tracking-[0.3em] uppercase">
            Sean McCabe
          </span>
          <a
            href="/m"
            className="font-mono text-xs text-retro-cream/50 hover:text-retro-brass transition-colors border border-retro-cream/20 px-3 py-1 rounded"
          >
            Mobile View
          </a>
        </div>
      </nav>

      {/* Hint text */}
      <div className="fixed bottom-6 left-0 right-0 z-40 text-center">
        <p className="font-mono text-xs text-retro-cream/30 tracking-widest">
          CLICK OBJECTS TO EXPLORE • DRAG TO ROTATE • SCROLL TO ZOOM
        </p>
      </div>

      {/* 3D Canvas */}
      <Canvas
        shadows
        gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.2 }}
        onCreated={() => setLoaded(true)}
      >
        <Suspense fallback={null}>
          <Scene />
          {/* Post-processing for that warm analog feel */}
          <EffectComposer>
            <Bloom
              intensity={0.3}
              luminanceThreshold={0.8}
              luminanceSmoothing={0.9}
            />
            <Vignette darkness={0.5} offset={0.3} />
            <ChromaticAberration offset={[0.0005, 0.0005]} />
          </EffectComposer>
        </Suspense>
      </Canvas>
    </div>
  )
}
