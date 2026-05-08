/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=globe-displacement&gl=1
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: data-asset
 * CORS check: not-checked
 * ROOT_PATH injected: true
 */
var ROOT_PATH = 'https://echarts.apache.org/examples';

/*
title: Globe Displacement
category: globe
titleCN: 地形位移
*/
option = {
    globe: {
        displacementTexture: ROOT_PATH + '/data-gl/asset/bathymetry_bw_composite_4k.jpg',
        displacementScale: 0.1,
        displacementQuality: 'ultra',
        shading: 'realistic',
        realisticMaterial: {
            roughness: 0.8,
            metalness: 0
        },
        postEffect: {
            enable: true,
            SSAO: {
                enable: true,
                radius: 2,
                intensity: 1.5,
                quality: 'high'
            }
        },
        temporalSuperSampling: {
            enable: true
        },
        light: {
            ambient: {
                intensity: 0
            },
            main: {
                intensity: 1,
                shadow: true
            },
            ambientCubemap: {
                texture: ROOT_PATH + '/data-gl/asset/pisa.hdr',
                exposure: 1,
                diffuseIntensity: 0.2
            }
        },
        viewControl: {
            autoRotate: false
        },
        debug: {
            wireframe: {
                show: true
            }
        }
    },
    series: []
};


try {
  if (typeof option !== 'undefined' && option && typeof myChart !== 'undefined' && myChart && typeof myChart.setOption === 'function') {
    myChart.setOption(option);
  }
} catch (error) {
  setTimeout(function () {
    throw error;
  });
}
