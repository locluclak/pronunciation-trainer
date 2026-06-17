
import json
import os
import base64
import wave
import tempfile

VOICES_DIR = os.path.join(os.path.dirname(__file__), 'voices')
VOICE_MAP = {
    'en': os.path.join(VOICES_DIR, 'en_US-lessac-medium.onnx'),
    'de': os.path.join(VOICES_DIR, 'de_DE-thorsten-medium.onnx'),
}

_voices = {}


def _get_voice(language):
    if language not in _voices:
        from piper import PiperVoice
        model_path = VOICE_MAP.get(language)
        if not model_path or not os.path.exists(model_path):
            raise ValueError(f'No voice model for language: {language}')
        _voices[language] = PiperVoice.load(model_path)
    return _voices[language]


def lambda_handler(event, context):
    body = json.loads(event['body'])

    text_string = body.get('value', '')
    language = body.get('language', 'en')

    if not text_string.strip():
        return {
            'statusCode': 200,
            'headers': {
                'Access-Control-Allow-Headers': '*',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Methods': 'OPTIONS,POST,GET'
            },
            'body': json.dumps({"wavBase64": ""})
        }

    voice = _get_voice(language)

    tmp = tempfile.NamedTemporaryFile(suffix='.wav', delete=False)
    tmp.close()

    try:
        with wave.open(tmp.name, 'wb') as wf:
            voice.synthesize_wav(text_string, wf)

        with open(tmp.name, 'rb') as f:
            audio_bytes = f.read()
    finally:
        os.remove(tmp.name)

    return {
        'statusCode': 200,
        'headers': {
            'Access-Control-Allow-Headers': '*',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'OPTIONS,POST,GET'
        },
        'body': json.dumps({
            "wavBase64": base64.b64encode(audio_bytes).decode('utf-8'),
        })
    }
