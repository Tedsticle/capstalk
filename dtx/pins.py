"""Exact versions and SHA-256 fingerprints of everything the app downloads.

Written by tools/update_pins.py. A download that does not match is thrown away, so a
damaged, swapped or tampered file never gets loaded.
"""

# model repository -> (revision, {file: sha256, or git id for small text files})
MODELS = {
    "Systran/faster-whisper-large-v3": ("edaa852ec7e145841d8ffdb056a99866b5f0a478", {
        ".gitattributes": "a6344aac8c09253b3b630fb776ae94478aa0275b",
        "README.md": "a84bfa7f20cac02ea5a99efa5eaf687ad58c1caf",
        "config.json": "75336feae814999bae6ccccdecf177639ffc6f9d",
        "model.bin": "69f74147e3334731bc3a76048724833325d2ec74642fb52620eda87352e3d4f1",
        "preprocessor_config.json": "931c77a740890c46365c7ae0c9d350ba3cca908f",
        "tokenizer.json": "3a5e2ba63acdcac9a19ba56cf9bd27f185bfff61",
        "vocabulary.json": "0adcd01e7c237205d593b707e66dd5d7bc785d2d",
    }),
    "Systran/faster-whisper-medium": ("08e178d48790749d25932bbc082711ddcfdfbc4f", {
        ".gitattributes": "c7d9f3332a950355d5a77d85000f05e6f45435ea",
        "README.md": "68a6ff5e20f337a8b4e27e4ea4cca73afb9a40fb",
        "config.json": "242aa06a480a7b5509375c645097e87af5136774",
        "model.bin": "9b45e1009dcc4ab601eff815b61d80e60ce3fd8c74c1a14f4a282258286b51ae",
        "tokenizer.json": "7818adb6de9fa3064d3ff81226fdd675be1f6344",
        "vocabulary.txt": "c9074644d9d1205686f16d411564729461324b75",
    }),
    "Systran/faster-whisper-small": ("536b0662742c02347bc0e980a01041f333bce120", {
        ".gitattributes": "c7d9f3332a950355d5a77d85000f05e6f45435ea",
        "README.md": "16511f6106ead2fbc3a1480957a217c2661a5a98",
        "config.json": "e5047537059bd8f182d9ca64c470201585015187",
        "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
        "tokenizer.json": "7818adb6de9fa3064d3ff81226fdd675be1f6344",
        "vocabulary.txt": "c9074644d9d1205686f16d411564729461324b75",
    }),
    "Wespeaker/wespeaker-voxceleb-resnet34-LM": ("f0c48c298fd835726c27956a5d617bad7115627e", {
        ".gitattributes": "0867b964ea696fcfe9ab455fa26ba8778e2b8932",
        "README.md": "791af3290910857fce8149a7b550e55fde75e274",
        "avg_model": "9872b375f2c6a3851ca471cbbf59e06efd23a627d78bf5872e1f0269fd298449",
        "config.yaml": "1941982501edc3909a56c9bca025fecf10cf28d2",
        "voxceleb_resnet34_LM.onnx": "7bb2f06e9df17cdf1ef14ee8a15ab08ed28e8d0ef5054ee135741560df2ec068",
    }),
    "jncraton/m2m100_1.2B-ct2-int8": ("e50078df6be13a88592b70ea42f4d74c2082e448", {
        ".gitattributes": "a6344aac8c09253b3b630fb776ae94478aa0275b",
        "README.md": "11b126a4d5fd67f99f4037adf715a23edce628c3",
        "config.json": "caabe03149031fc83c5c898c774f9a851ba91f1f",
        "generation_config.json": "ba941101cd3e90b113db16712f4a20372268e767",
        "model.bin": "c97df052a558895317312470e1ff7cb8eae5416f7ae16214a2983c6853dd3ce5",
        "sentencepiece.bpe.model": "d8f7c76ed2a5e0822be39f0a4f95a55eb19c78f4593ce609e2edbc2aea4d380a",
        "shared_vocabulary.json": "7fbe484413e3a8b90e20dade34d3519a8a324255",
        "special_tokens_map.json": "c6c3195f9bb7856df9a3fdd0252bcf99ff209f5d",
        "tokenizer_config.json": "855fffc4cd7e8e7f863f0be3e929a9c828beaf1b",
        "vocab.json": "380e263bf4efc45fa72251fb19336a9593307bc4",
    }),
    "jncraton/m2m100_418M-ct2-int8": ("7c1b2620a4e58dacecbd8bf89cfd6da7eb9eb7b0", {
        ".gitattributes": "a6344aac8c09253b3b630fb776ae94478aa0275b",
        "README.md": "98b99edb1de68441bb0c87a9645c8f2e35ea34d0",
        "config.json": "caabe03149031fc83c5c898c774f9a851ba91f1f",
        "generation_config.json": "ba941101cd3e90b113db16712f4a20372268e767",
        "model.bin": "d6703dd9f920ff896e45c3d97b490761bed5944937b90bbe6a7245f5652542d4",
        "sentencepiece.bpe.model": "d8f7c76ed2a5e0822be39f0a4f95a55eb19c78f4593ce609e2edbc2aea4d380a",
        "shared_vocabulary.json": "7fbe484413e3a8b90e20dade34d3519a8a324255",
        "special_tokens_map.json": "c6c3195f9bb7856df9a3fdd0252bcf99ff209f5d",
        "tokenizer_config.json": "6584fc74f646afb2a408f08e244219bd1434000a",
        "vocab.json": "380e263bf4efc45fa72251fb19336a9593307bc4",
    }),
    "mobiuslabsgmbh/faster-whisper-large-v3-turbo": ("0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf", {
        ".gitattributes": "a6344aac8c09253b3b630fb776ae94478aa0275b",
        "README.md": "284b65fb822d8d95331b288fc2af14bc28ce3db7",
        "config.json": "0351d1d6870005e865747b781b5d7c23ea0459cd",
        "model.bin": "e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da",
        "preprocessor_config.json": "931c77a740890c46365c7ae0c9d350ba3cca908f",
        "tokenizer.json": "17456db595adc78a973f97d69d8cb50bc87c0b1c",
        "vocabulary.json": "0adcd01e7c237205d593b707e66dd5d7bc785d2d",
    }),
    "onnx-community/whisper-large-v3-turbo": ("360ebcde2559d60bb474678be3c1de9ef347d01a", {
        "onnx/encoder_model_fp16.onnx": "fdadc70836e6b028fd5e580417c312208dad073d2d01e509e2d127c1373399d8",
    }),
}

# NVIDIA package -> (version, wheel file, sha256)
WHEELS = {
    "nvidia-cublas-cu12": ("12.9.2.10", "nvidia_cublas_cu12-12.9.2.10-py3-none-win_amd64.whl",
        "623f43027d40d44ceadf0043f002bd25cf353e8f13ce90b9a87057019f560661"),
    "nvidia-cudnn-cu12": ("9.28.1.4", "nvidia_cudnn_cu12-9.28.1.4-py3-none-win_amd64.whl",
        "3467aafa9b260e6adf5fbbfc0e21d180133305b42032aa1160be2d3142bb8b09"),
}
