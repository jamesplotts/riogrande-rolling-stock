using System;
using Helpers;
using KeyValue.Runtime;
using Model;
using RollingStock;
using UnityEngine;

namespace RioGrandeStock
{
    // Paints the car body from the car's style: each of the renderer's materials takes the
    // colour (and finish) of its style class, "Renderer.<class>", and again whenever the
    // style changes. The game's CarColorizer holds on to the materials it was given; this
    // paints whatever the renderer is using at the time.
    internal sealed class StylePainter : MonoBehaviour
    {
        private static readonly int BaseColor = Shader.PropertyToID("_BaseColor");
        private static readonly int ParamsBase = Shader.PropertyToID("_PaintParamsBase");

        private string _car;
        private StyleSource _source;
        private Renderer _renderer;
        private string[] _classes;
        private IDisposable _subscription;

        public void Setup(string car, StyleSource source, Renderer renderer, string[] classes)
        {
            _car = car;
            _source = source;
            _renderer = renderer;
            _classes = classes;
        }

        private void OnEnable()
        {
            if (_source == null)
                return;
            _subscription = _source.Observe(Paint, callInitial: true);
        }

        private void OnDisable()
        {
            _subscription?.Dispose();
            _subscription = null;
        }

        private void Paint(CarStyle style)
        {
            if (_renderer == null)
                return;
            Material[] materials = _renderer.sharedMaterials;
            string body = null;
            for (int i = 0; i < materials.Length && i < _classes.Length; i++)
            {
                Material m = materials[i];
                if (m == null || style == null)
                    continue;
                Value value = style.ResolveProperty("Renderer", _classes[i], null, "color");
                string text = value.Type == KeyValue.Runtime.ValueType.Null ? null : value.StringValue;
                if (text == null || !PaintMaterial.TryParse(text, out var paint))
                    continue;
                m.SetColor(BaseColor, paint.Color);
                if (m.HasProperty(ParamsBase))
                    m.SetVector(ParamsBase, paint.ShaderParams);
                if (_classes[i] == "body")
                    body = text;
            }
            ModEntry.Log?.Debug($"RioGrandeStock: {_car} painted for style \"{style?.Identifier ?? "(none)"}\", body {body ?? "(unset)"}.");
        }
    }
}
