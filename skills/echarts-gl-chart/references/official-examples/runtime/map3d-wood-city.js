/**
 * Source: https://echarts.apache.org/examples/zh/editor.html?c=map3d-wood-city&gl=1
 * Source commit: 3b419dd6bb0497044f857b332d97be7e71a9bd20
 * Requires external assets: data-asset
 * CORS check: not-checked
 * ROOT_PATH injected: true
 */
var ROOT_PATH = 'https://echarts.apache.org/examples';

/*
title: Wood City
category: map3D
titleCN: 木质风格城市
*/
$.getJSON(ROOT_PATH + '/data-gl/asset/data/buildings.json', function (buildingsGeoJSON) {
    echarts.registerMap('buildings', buildingsGeoJSON);
    var regions = buildingsGeoJSON.features.map(function (feature) {
        return {
            name: feature.properties.name,
            value: Math.max(Math.sqrt(feature.properties.height), 0.1),
            height: Math.max(Math.sqrt(feature.properties.height), 0.1)
        };
    });
    myChart.setOption({
        series: [
            {
                type: 'map3D',
                map: 'buildings',
                shading: 'realistic',
                realisticMaterial: {
                    roughness: 0.6,
                    textureTiling: 20,
                    detailTexture: ROOT_PATH + '/data-gl/asset/woods.jpg'
                },
                postEffect: {
                    enable: true,
                    bloom: {
                        enable: false
                    },
                    SSAO: {
                        enable: true,
                        quality: 'medium',
                        radius: 10,
                        intensity: 1.2
                    },
                    depthOfField: {
                        enable: false,
                        focalRange: 5,
                        fstop: 1,
                        blurRadius: 6
                    }
                },
                groundPlane: {
                    show: true,
                    color: '#333'
                },
                light: {
                    main: {
                        intensity: 6,
                        shadow: true,
                        shadowQuality: 'high',
                        alpha: 30
                    },
                    ambient: {
                        intensity: 0
                    },
                    ambientCubemap: {
                        texture: ROOT_PATH + '/data-gl/asset/canyon.hdr',
                        exposure: 2,
                        diffuseIntensity: 1,
                        specularIntensity: 1
                    }
                },
                viewControl: {
                    minBeta: -360,
                    maxBeta: 360
                },
                itemStyle: {
                    areaColor: '#666'
                },
                label: {
                    color: 'white'
                },
                silent: true,
                instancing: true,
                boxWidth: 200,
                boxHeight: 1,
                data: regions
            }
        ]
    });
});


try {
  if (typeof option !== 'undefined' && option && typeof myChart !== 'undefined' && myChart && typeof myChart.setOption === 'function') {
    myChart.setOption(option);
  }
} catch (error) {
  setTimeout(function () {
    throw error;
  });
}
