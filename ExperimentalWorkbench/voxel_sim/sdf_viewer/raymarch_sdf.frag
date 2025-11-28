#version 330 core
out vec4 FragColor;

uniform sampler3D sdfTex;
uniform vec3 camPos;
uniform mat4 camRot;
uniform vec2 resolution;
uniform float voxelScale;
uniform float stepScale;
uniform float maxDist;
uniform float clipPlane;

// Sample SDF from texture
float sdfSample(vec3 p){
    return texture(sdfTex, p).r;
}

// Numerical gradient
vec3 calcNormal(vec3 p){
    float e=0.002;
    float dx=sdfSample(p+vec3(e,0,0))-sdfSample(p-vec3(e,0,0));
    float dy=sdfSample(p+vec3(0,e,0))-sdfSample(p-vec3(0,e,0));
    float dz=sdfSample(p+vec3(0,0,e))-sdfSample(p-vec3(0,0,e));
    return normalize(vec3(dx,dy,dz));
}

// Edge highlighter
float edgeDetect(vec3 n){
    return clamp(pow(1.0 - dot(n, vec3(0,0,1)), 4.0), 0.0, 1.0);
}

// SSAO approximation (cheap)
float ao(vec3 p, vec3 n){
    float occ=0.0;
    float sc=0.015;
    for(int i=1;i<=5;i++){
        float d=float(i)*sc;
        occ+=max(0.0, sdfSample(p+n*d));
    }
    return clamp(1.0 - occ*0.25, 0.0, 1.0);
}

void main(){
    vec2 uv = gl_FragCoord.xy / resolution - 0.5;
    vec3 dir = normalize((camRot * vec4(uv,1.0,0.0)).xyz);

    float t=0.0;
    vec3 p;

    for(int i=0;i<512;i++){
        p = camPos + dir*t;
        if(p.z < clipPlane) break;

        // convert to texture coordinates
        vec3 tex = p * voxelScale;

        float d = sdfSample(tex);

        if(d < 0.001){
            vec3 n = calcNormal(tex);
            float aoVal = ao(tex,n);
            float edge = edgeDetect(n);

            vec3 base = mix(vec3(0.8,0.7,0.65), vec3(0.95), aoVal);
            base = mix(base, vec3(0.0,0.0,0.0), edge);

            FragColor = vec4(base, 1.0);
            return;
        }

        t += d * stepScale;
        if(t > maxDist) break;
    }

    FragColor = vec4(0.12,0.12,0.15,1.0);
}
