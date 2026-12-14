"use client";
import {Canvas,useFrame,useThree} from "@react-three/fiber";
import {ContactShadows,Grid,OrbitControls,Stars,Text} from "@react-three/drei";
import {Component,Suspense,useEffect,useMemo,useRef,useState,type ReactNode} from "react";
import * as THREE from "three";
import {RoomEnvironment} from "three/examples/jsm/environments/RoomEnvironment.js";
import type {OrbitControls as OrbitControlsImpl} from "three-stdlib";
import {useRooH} from "@/lib/store";
import {NeuralLab} from "./neural-lab";

const stateColors:Record<string,string>={idle:"#63dff7",connecting:"#947dff",listening:"#79efff",processing:"#ad8cff",speaking:"#f2fdff",interrupted:"#ffd37d",reconnecting:"#947dff",disconnected:"#385069",error:"#ff6685"};
const planetData:Array<[number,string,number,number]>=[[.16,"#9f9185",1.8,.9],[.22,"#e7b56b",2.35,.65],[.24,"#48a9ff",2.95,.5],[.19,"#df6348",3.5,.4],[.48,"#d7a873",4.4,.22],[.42,"#f0d29d",5.4,.17],[.34,"#8be2ee",6.25,.12],[.32,"#5076da",7,.1]];

const neuralVertexShader=`
  attribute float aPhase;
  attribute float aSize;
  uniform float uTime;
  uniform float uAmplitude;
  varying float vPhase;
  void main(){
    vPhase=aPhase;
    vec3 displaced=position;
    displaced.x+=sin(uTime*.7+aPhase*6.283)*.018;
    displaced.y+=cos(uTime*.55+aPhase*9.1)*.014;
    vec4 viewPosition=modelViewMatrix*vec4(displaced,1.0);
    gl_Position=projectionMatrix*viewPosition;
    gl_PointSize=aSize*(1.0+uAmplitude*.65)*(8.0/-viewPosition.z);
  }
`;
const neuralFragmentShader=`
  uniform vec3 uColor;
  uniform float uTime;
  varying float vPhase;
  void main(){
    float radius=length(gl_PointCoord-.5);
    float halo=1.0-smoothstep(.12,.5,radius);
    float signal=.58+.42*sin(uTime*1.6-vPhase*18.0);
    gl_FragColor=vec4(uColor,halo*signal*.82);
  }
`;
const signalVertexShader=`
  attribute float aPhase;
  varying float vPhase;
  void main(){vPhase=aPhase;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}
`;
const signalFragmentShader=`
  uniform vec3 uColor;
  uniform float uTime;
  varying float vPhase;
  void main(){
    float pulse=pow(max(0.0,sin(uTime*1.25-vPhase*6.283)),10.0);
    gl_FragColor=vec4(uColor,.035+pulse*.5);
  }
`;

function seeded(index:number){const value=Math.sin(index*127.1+311.7)*43758.5453;return value-Math.floor(value)}

function Spirit(){
  const root=useRef<THREE.Group>(null),particlesRef=useRef<THREE.ShaderMaterial>(null),signalsRef=useRef<THREE.ShaderMaterial>(null),light=useRef<THREE.PointLight>(null);
  const voice=useRooH(s=>s.voice),amp=useRooH(s=>s.amplitude),gesture=useRooH(s=>s.gesture),quality=useRooH(s=>s.quality),color=stateColors[voice];
  const geometry=useMemo(()=>{
    const count=quality==="high"?9800:4200,positions=new Float32Array(count*3),phases=new Float32Array(count),sizes=new Float32Array(count);
    const clusters=[[-.62,.15,.08],[.5,.38,-.12],[-.18,-.48,.24],[.25,-.08,-.55],[.08,.62,.35]];
    for(let i=0;i<count;i++){
      const branch=i%17===0,cluster=clusters[Math.floor(seeded(i*7)*clusters.length)],angle=seeded(i*3+1)*Math.PI*2;
      const radius=(branch ? .25 : .035)+Math.pow(seeded(i*3+2),2)*(branch ? 1.35 : .48),curl=angle+radius*4.2;
      positions[i*3]=cluster[0]+Math.cos(curl)*radius*(.65+seeded(i+8)*.55);
      positions[i*3+1]=cluster[1]+Math.sin(curl)*radius*.56+(seeded(i+12)-.5)*radius;
      positions[i*3+2]=cluster[2]+Math.sin(angle*1.7)*radius*.72+(seeded(i+15)-.5)*.16;
      phases[i]=seeded(i*3+4);sizes[i]=.75+seeded(i*3+5)*1.45;
    }
    const edgeCount=quality==="high"?1080:460,edges=new Float32Array(edgeCount*2*3),edgePhases=new Float32Array(edgeCount*2);
    for(let i=0;i<edgeCount;i++){
      const a=Math.floor(seeded(i*2+9)*count),b=(a+1+Math.floor(seeded(i*2+10)*Math.min(72,count-1)))%count;
      for(let end=0;end<2;end++){
        const index=end?b:a,offset=(i*2+end)*3;
        edges[offset]=positions[index*3];edges[offset+1]=positions[index*3+1];edges[offset+2]=positions[index*3+2];
        edgePhases[i*2+end]=phases[index];
      }
    }
    const points=new THREE.BufferGeometry();points.setAttribute("position",new THREE.BufferAttribute(positions,3));points.setAttribute("aPhase",new THREE.BufferAttribute(phases,1));points.setAttribute("aSize",new THREE.BufferAttribute(sizes,1));
    const lines=new THREE.BufferGeometry();lines.setAttribute("position",new THREE.BufferAttribute(edges,3));lines.setAttribute("aPhase",new THREE.BufferAttribute(edgePhases,1));
    return{points,lines};
  },[quality]);
  const particleUniforms=useMemo(()=>({uTime:{value:0},uAmplitude:{value:0},uColor:{value:new THREE.Color(color)}}),[color]);
  const signalUniforms=useMemo(()=>({uTime:{value:0},uColor:{value:new THREE.Color(color)}}),[color]);
  useFrame((state,delta)=>{
    const t=state.clock.elapsedTime,active=voice==="listening"||voice==="processing"||voice==="speaking",compact=false;
    if(root.current){
      const targetX=compact?-2.25:gesture?(gesture.pointer.x-.5)*.65:0;
      root.current.position.x=THREE.MathUtils.damp(root.current.position.x,targetX,2.1,delta);
      root.current.position.y=Math.sin(t*.46)*.055;
      root.current.scale.setScalar(THREE.MathUtils.damp(root.current.scale.x,compact?.42:1.28,2.1,delta));
      root.current.rotation.y+=delta*(voice==="processing"?.24:.065);
      root.current.rotation.z=Math.sin(t*.22)*.035;
    }
    const particle=particlesRef.current,signal=signalsRef.current;
    if(particle){particle.uniforms.uTime.value=t;particle.uniforms.uAmplitude.value=amp+(active?.12:0);particle.uniforms.uColor.value.set(color)}
    if(signal){signal.uniforms.uTime.value=t;signal.uniforms.uColor.value.set(color)}
    if(light.current)light.current.intensity=2.2+amp*11+(active?1.2:0);
  });
  useEffect(()=>()=>{geometry.points.dispose();geometry.lines.dispose()},[geometry]);
  return <group ref={root} position={[0,0,0]}>
    <lineSegments geometry={geometry.lines}><shaderMaterial ref={signalsRef} uniforms={signalUniforms} vertexShader={signalVertexShader} fragmentShader={signalFragmentShader} transparent blending={THREE.AdditiveBlending} depthWrite={false}/></lineSegments>
    <points geometry={geometry.points}><shaderMaterial ref={particlesRef} uniforms={particleUniforms} vertexShader={neuralVertexShader} fragmentShader={neuralFragmentShader} transparent blending={THREE.AdditiveBlending} depthWrite={false}/></points>
    <pointLight ref={light} color={color} intensity={2.2} distance={5.5}/>
  </group>
}

function StudioLighting(){
  const {gl,scene}=useThree();
  useEffect(()=>{
    const generator=new THREE.PMREMGenerator(gl),room=new RoomEnvironment();
    const environment=generator.fromScene(room,.04),previous=scene.environment;
    scene.environment=environment.texture;
    room.dispose();generator.dispose();
    return()=>{scene.environment=previous;environment.dispose()};
  },[gl,scene]);
  return null;
}
function CosmicUniverse(){
  const group=useRef<THREE.Group>(null),quality=useRooH(s=>s.quality);
  const geometry=useMemo(()=>{
    const count=quality==="high"?4200:1800,positions=new Float32Array(count*3),colors=new Float32Array(count*3),palette=[new THREE.Color("#00d9ff"),new THREE.Color("#7655ff"),new THREE.Color("#d9f7ff")];
    for(let i=0;i<count;i++){const arm=i%5,turn=seeded(i*4)*Math.PI*7,r=3+Math.pow(seeded(i*4+1),.65)*44,jitter=(seeded(i*4+2)-.5)*3.8,a=turn+arm*Math.PI*.4;positions[i*3]=Math.cos(a)*r+jitter;positions[i*3+1]=(seeded(i*4+3)-.5)*10+r*.045*Math.sin(a*2);positions[i*3+2]=Math.sin(a)*r+jitter;const c=palette[i%palette.length];colors.set([c.r,c.g,c.b],i*3)}
    const points=new THREE.BufferGeometry();points.setAttribute("position",new THREE.BufferAttribute(positions,3));points.setAttribute("color",new THREE.BufferAttribute(colors,3));return points;
  },[quality]);
  useEffect(()=>()=>geometry.dispose(),[geometry]);
  useFrame((state,delta)=>{if(group.current){group.current.rotation.y+=delta*.0025;group.current.rotation.z=Math.sin(state.clock.elapsedTime*.035)*.025}});
  return <group ref={group}><points geometry={geometry}><pointsMaterial size={.075} vertexColors transparent opacity={.72} sizeAttenuation depthWrite={false} blending={THREE.AdditiveBlending}/></points><Stars radius={110} depth={70} count={quality==="high"?2600:1100} factor={3} fade speed={.12}/>{[[18,5,-30],[-28,-3,-42],[32,8,-55]].map((p,i)=><group key={i} position={p as [number,number,number]} rotation={[1.15,i*.7,.2]}><mesh><ringGeometry args={[1.3,8,96]}/><meshBasicMaterial color={i===1?"#7655ff":"#178bff"} transparent opacity={.07} side={THREE.DoubleSide} depthWrite={false}/></mesh><pointLight color={i===1?"#7655ff":"#00d9ff"} intensity={8} distance={18}/></group>)}</group>
}
const hubView = { radius: 8.6, far: 11.5, minPitch: 1.31, maxPitch: 1.51, yaw: 0.86 };
const hubZooms: Record<string, number> = { closer: 7.6, core: hubView.radius, network: 10.2, universe: 11.5, galaxy: 11.5 };

function SceneCameraDirector({ reduced }: { reduced: boolean }) {
  const { camera, size, invalidate } = useThree();
  const compact = false;
  const aspect = size.width / Math.max(1, size.height);
  const yawLimit = compact ? 0.48 : hubView.yaw;
  const targetX = compact ? (aspect < 0.8 ? -0.63 : -0.95) : 0;
  const platformScale = THREE.MathUtils.clamp(aspect / 0.78, 0.65, 1);
  const stageHalfWidth = 2.74 * platformScale + (compact ? (aspect < 0.8 ? 0.2 : 1.15) : 0.1);
  const minDistance = THREE.MathUtils.clamp(1.3 + stageHalfWidth / (0.424 * Math.max(0.36, aspect)),
    compact ? 8.9 : 7.6, 11.2);
  const controls = useRef<OrbitControlsImpl>(null);
  const destination = useRef<number | undefined>(undefined);
  const previous = useRef<{ x: number; y: number; spread?: number } | undefined>(undefined);
  const offset = useMemo(() => new THREE.Vector3(), []);
  const spherical = useMemo(() => new THREE.Spherical(), []);
  const target = useMemo<[number, number, number]>(() => [targetX, 0.15, 0], [targetX]);

  useEffect(() => {
    const navigate = (event: Event) => {
      const name = (event as CustomEvent<{ destination: string }>).detail.destination;
      destination.current = hubZooms[name] ?? hubView.radius;
      invalidate();
    };
    const reset = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || !controls.current) return;
      destination.current = undefined;
      previous.current = undefined;
      camera.position.set(targetX, 1.1, Math.max(hubView.radius, minDistance));
      controls.current.update();
      invalidate();
    };
    window.addEventListener("rooh:navigate", navigate);
    window.addEventListener("keydown", reset);
    return () => {
      window.removeEventListener("rooh:navigate", navigate);
      window.removeEventListener("keydown", reset);
    };
  }, [camera, invalidate, minDistance, targetX]);

  useEffect(() => {
    controls.current?.update();
    invalidate();
  }, [invalidate, minDistance, targetX, yawLimit]);

  useFrame((_, delta) => {
    const control = controls.current;
    if (!control) return;
    const { gesture } = useRooH.getState();
    const dt = Math.min(delta, 0.05);
    spherical.setFromVector3(offset.copy(camera.position).sub(control.target));
    let changed = false;
    if (gesture?.hands === 2 && gesture.spread !== undefined) {
      if (previous.current?.spread !== undefined) {
        const change = gesture.spread - previous.current.spread;
        if (Math.abs(change) > 0.002) {
          spherical.radius -= change * 13;
          destination.current = undefined;
          changed = true;
        }
      }
      previous.current = { ...gesture.pointer, spread: gesture.spread };
    } else if (gesture?.pinching && gesture.target === "scene") {
      if (previous.current && previous.current.spread === undefined) {
        spherical.theta -= (gesture.pointer.x - previous.current.x) * 3.2;
        spherical.phi += (gesture.pointer.y - previous.current.y) * 2.4;
        destination.current = undefined;
        changed = true;
      }
      previous.current = { ...gesture.pointer };
    } else {
      previous.current = undefined;
    }
    if (destination.current !== undefined) {
      const radius = THREE.MathUtils.clamp(destination.current, minDistance, hubView.far);
      spherical.radius = reduced ? radius : THREE.MathUtils.damp(spherical.radius, radius, 3, dt);
      if (Math.abs(spherical.radius - radius) < 0.02) destination.current = undefined;
      changed = true;
    }
    if (!changed) return;
    spherical.radius = THREE.MathUtils.clamp(spherical.radius, minDistance, hubView.far);
    spherical.phi = THREE.MathUtils.clamp(spherical.phi, hubView.minPitch, hubView.maxPitch);
    spherical.theta = THREE.MathUtils.clamp(spherical.theta, -yawLimit, yawLimit);
    camera.position.copy(offset.setFromSpherical(spherical).add(control.target));
    control.update();
  });

  return <OrbitControls ref={controls} makeDefault enableDamping={!reduced} dampingFactor={0.08}
    enablePan={false} minDistance={minDistance} maxDistance={hubView.far}
    minPolarAngle={hubView.minPitch} maxPolarAngle={hubView.maxPitch}
    minAzimuthAngle={-yawLimit} maxAzimuthAngle={yawLimit}
    target={target} onStart={() => { destination.current = undefined; }}/>;
}
function AdaptiveGraphicsController(){
  const elapsed=useRef(0),slow=useRef(0),average=useRef(.016),frames=useRef(0),sample=useRef(0);
  useFrame((_,delta)=>{
    frames.current++;sample.current+=delta;if(sample.current>=1){window.dispatchEvent(new CustomEvent("rooh:fps",{detail:Math.round(frames.current/sample.current)}));frames.current=0;sample.current=0;}
    if(delta>.2)return;
    const dt=Math.min(delta,.05);elapsed.current+=dt;
    average.current=average.current*.96+dt*.04;
    if(elapsed.current<8)return;
    slow.current=average.current>.034?slow.current+dt:Math.max(0,slow.current-dt);
    if(slow.current<6)return;
    const {quality,set}=useRooH.getState();
    if(quality!=="low")set({quality:quality==="high"?"balanced":"low"});
    elapsed.current=0;slow.current=0;average.current=.016;
  });
  return null;
}
function World({entry,reduced}:{entry:"dormant"|"permission"|"awakening"|"returning"|"active";reduced:boolean}){const quality=useRooH(s=>s.quality);return <><StudioLighting/><SceneCameraDirector reduced={reduced}/><AdaptiveGraphicsController/><NeuralLab profile={quality} entry={entry} reduced={reduced}/></>}
export function CoreScene({entry}:{entry:"dormant"|"permission"|"awakening"|"returning"|"active"}){const quality=useRooH(s=>s.quality),set=useRooH(s=>s.set),[visible,setVisible]=useState(true),[reduced,setReduced]=useState(false),dpr=useMemo<[number,number]>(()=>quality==="high"?[1,Math.min(2,devicePixelRatio)]:quality==="balanced"?[.85,1.2]:[.7,1],[quality]);useEffect(()=>{const query=matchMedia("(prefers-reduced-motion: reduce)"),update=()=>setReduced(query.matches),visibility=()=>setVisible(!document.hidden);update();visibility();query.addEventListener("change",update);document.addEventListener("visibilitychange",visibility);return()=>{query.removeEventListener("change",update);document.removeEventListener("visibilitychange",visibility)}},[]);return <Canvas shadows={quality==="high"} dpr={dpr} frameloop={visible&&!reduced?"always":"demand"} camera={{position:[0,1.1,8.6],fov:46}} gl={{antialias:quality!=="low",powerPreference:"high-performance",alpha:false}}><Suspense fallback={null}><World entry={entry} reduced={reduced}/></Suspense></Canvas>}
