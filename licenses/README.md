# Third-party notices

JEV-NPC uses the community C-Tianyu/NanoJev checkpoint and TianyuCodings/NanoJev decision-network design. Its Qwen3 backbone follows the Qwen and Hugging Face architecture. The local implementation loads all trained decision-head parameters; it is not a language-model substitution.

Source weights are stored as float16 in the distributable to reduce archive size and converted to float32 for CPU computation. Exact source and derived hashes are in models/nanojev/provenance.json. Numerical probe results are documented separately from behavioral tests.

Electron, Chromium, Three.js, PyTorch, NumPy, Tokenizers, Safetensors and their dependencies retain their upstream licenses. Copies and source records are collected in this directory during the build. Complete Python dependency notices are also carried in the native runtime where required.

All original visual source art was generated for this project through the user-specified Sub2 image workflow. No source images from The Sims or Disco Elysium are distributed. The software uses locally installed Windows fonts; it does not redistribute font files.
