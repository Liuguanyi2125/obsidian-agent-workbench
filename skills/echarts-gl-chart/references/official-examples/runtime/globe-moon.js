/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=globe-moon&gl=1
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: data-asset
 * CORS check: not-checked
 * ROOT_PATH injected: true
 */
var ROOT_PATH = 'https://echarts.apache.org/examples';

/*
title: Moon
category: globe
titleCN: 月球
*/
option = {
    globe: {
        baseTexture: ROOT_PATH + '/data-gl/asset/moon-base.jpg',
        heightTexture: ROOT_PATH + '/data-gl/asset/moon-bump.jpg',
        displacementScale: 0.05,
        displacementQuality: 'medium',
        environment: ROOT_PATH + '/data-gl/asset/starfield.jpg',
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
                intensity: 1,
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
                intensity: 2,
                shadow: true
            },
            ambientCubemap: {
                texture: ROOT_PATH + '/data-gl/asset/pisa.hdr',
                exposure: 0,
                diffuseIntensity: 0.02
            }
        },
        viewControl: {
            autoRotate: false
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
