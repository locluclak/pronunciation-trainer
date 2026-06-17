# Force UTF-8 encoding for all file opens on Windows to avoid UnicodeDecodeErrors
import sys
import os
if sys.platform.startswith('win'):
    import builtins
    import pathlib

    original_open = builtins.open
    def patched_open(*args, **kwargs):
        mode = kwargs.get('mode', args[1] if len(args) > 1 else 'r')
        if 'b' not in mode and 'encoding' not in kwargs:
            kwargs['encoding'] = 'utf-8'
        return original_open(*args, **kwargs)
    builtins.open = patched_open

    original_path_open = pathlib.Path.open
    def patched_path_open(self, *args, **kwargs):
        mode = kwargs.get('mode', args[0] if len(args) > 0 else 'r')
        if 'b' not in mode and 'encoding' not in kwargs:
            kwargs['encoding'] = 'utf-8'
        return original_path_open(self, *args, **kwargs)
    pathlib.Path.open = patched_path_open

from flask import Flask, render_template, request, make_response
import webbrowser
from flask_cors import CORS
import json

# Lazy-loaded modules — loaded on first request, not at startup
_lambdaTTS = None
_lambdaSpeechToScore = None
_lambdaGetSample = None
_ipa_converters = None


def _get_lambdaTTS():
    global _lambdaTTS
    if _lambdaTTS is None:
        import lambdaTTS
        _lambdaTTS = lambdaTTS
    return _lambdaTTS


def _get_lambdaSpeechToScore():
    global _lambdaSpeechToScore
    if _lambdaSpeechToScore is None:
        import lambdaSpeechToScore
        _lambdaSpeechToScore = lambdaSpeechToScore
    return _lambdaSpeechToScore


def _get_lambdaGetSample():
    global _lambdaGetSample
    if _lambdaGetSample is None:
        import lambdaGetSample
        _lambdaGetSample = lambdaGetSample
    return _lambdaGetSample


def _get_ipa_converters():
    global _ipa_converters
    if _ipa_converters is None:
        import RuleBasedModels
        from phonemes.arpabet_to_ipa import sentence_phonemes_to_ipa
        _ipa_converters = {
            'en': RuleBasedModels.get_phonem_converter('en'),
        }
    return _ipa_converters


app = Flask(__name__)
cors = CORS(app)
app.config['CORS_HEADERS'] = '*'
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0

rootPath = ''


@app.route(rootPath+'/')
def main():
    response = make_response(render_template('main.html'))
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response


@app.route(rootPath+'/getAudioFromText', methods=['POST'])
def getAudioFromText():
    event = {'body': json.dumps(request.get_json(force=True))}
    result = _get_lambdaTTS().lambda_handler(event, [])
    if isinstance(result, dict) and 'body' in result:
        body = json.loads(result['body']) if isinstance(result['body'], str) else result['body']
        return json.dumps(body)
    return json.dumps(result)


@app.route(rootPath+'/getSample', methods=['POST'])
def getNext():
    event = {'body': json.dumps(request.get_json(force=True))}
    return _get_lambdaGetSample().lambda_handler(event, [])


@app.route(rootPath+'/getIPAForText', methods=['POST'])
def getIPAForText():
    try:
        data = request.get_json(force=True)
        text = data.get('text', '').strip()
        language = data.get('language', 'en')

        if not text:
            return json.dumps({'ipa': '', 'words': [], 'word_ipas': []})

        converters = _get_ipa_converters()
        converter = converters.get(language)
        if not converter:
            return json.dumps({'error': 'Language not supported'}), 400

        ipa_result = converter.convertToPhonem(text)

        if isinstance(ipa_result, list):
            words = text.split()
            word_ipas = []
            for word_phonemes in ipa_result:
                if isinstance(word_phonemes, list):
                    from phonemes.arpabet_to_ipa import phonemes_to_ipa
                    word_ipas.append(phonemes_to_ipa(word_phonemes))
                else:
                    word_ipas.append(str(word_phonemes))
            from phonemes.arpabet_to_ipa import sentence_phonemes_to_ipa
            full_ipa = sentence_phonemes_to_ipa(ipa_result)
        else:
            words = text.split()
            full_ipa = str(ipa_result)
            word_ipas = full_ipa.split()

        return json.dumps({
            'ipa': full_ipa,
            'words': words,
            'word_ipas': word_ipas
        })
    except Exception as e:
        print('Error in getIPAForText:', str(e))
        return json.dumps({'error': str(e)}), 500


@app.route(rootPath+'/GetAccuracyFromRecordedAudio', methods=['POST'])
def GetAccuracyFromRecordedAudio():

    try:
        event = {'body': json.dumps(request.get_json(force=True))}
        lambda_correct_output = _get_lambdaSpeechToScore().lambda_handler(event, [])
    except Exception as e:
        print('Error: ', str(e))
        import traceback
        traceback.print_exc()
        return json.dumps({
            'pronunciation_accuracy': '0',
            'overall': {'pronunciation': 0, 'fluency': 0, 'prosody': 0, 'completeness': 0},
            'word_scores': [],
            'prosody': {},
            'real_transcript': '',
            'ipa_transcript': '',
            'real_transcripts_ipa': '',
            'matched_transcripts_ipa': '',
            'pair_accuracy_category': '',
            'start_time': '',
            'end_time': '',
            'is_letter_correct_all_words': '',
            'error': str(e),
        })

    return lambda_correct_output


if __name__ == "__main__":
    print(os.getcwd())
    if os.environ.get('DOCKER') != '1':
        try:
            webbrowser.open_new('http://127.0.0.1:3000/')
        except Exception:
            pass
    app.run(host="0.0.0.0", port=3000)
