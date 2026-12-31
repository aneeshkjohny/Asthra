# Playground

In the Playground you give a model one input and look at the result, outside of any chat. Open it with the flask at the top.

![Two models got the same photo. Both found the car, the bicycle, the dog and the benches, and one found more plants.](../images/detect-objects.webp)

| Group | Test | Which models |
|---|---|---|
| Code | [Generate Code](#generate-code), [Review Code](#review-code) | All that can chat |
| Create | [Generate Pictures](#generate-pictures), [Generate Video](#generate-video) | [For pictures and video](models.md#for-pictures-and-video) |
| Understand | [Ask About a Picture](#ask-about-a-picture) | Those that can look at pictures |
| | [Detect Objects](#detect-objects), [Outline Objects](#outline-objects), [Estimate Depth](#estimate-depth) | [ONNX models](models.md#for-objects-and-depth) |
| | [Transcribe Speech](#transcribe-speech) | [Whisper](models.md#for-speech) |

## How a Test Works

1. Choose a test at the left. The examples in the middle are a good start.
2. Fill in the input, and choose the model above the result.
3. Select **Run**, or press <kbd>Ctrl</kbd> or <kbd>⌘</kbd>+<kbd>Enter</kbd>.

**Compare** adds a second model, which gets the same input. The two run one after the other, so that the times can be compared.

**Earlier Runs**, the clock at the top right, has your latest 50 tests. Open one to see it again or to give it to another model.

![The list of earlier tests, by day.](../images/earlier-runs.webp)

## Generate Code

Describe a small page. The model writes it, and you can use it right there. **Code** shows what it wrote.

![A tip calculator by two models. The page of the larger one works and looks tidy, that of the small one does not fit its frame.](../images/generate-code.webp)

## Review Code

Paste code or open a file. The comments of the model appear below the lines that they are about, with the old and the new line if it suggests a fix. Your files are not changed.

![A review of a small Python file. Below line 9, the model says that the discount is worked out wrongly, and suggests a fix.](../images/review-code.webp)

- **Look For**: bugs, security, speed, readability.
- **Depth**: only the worst, the usual, or thorough.
- **Lines**: comment only on these. The model still reads all of the code.
- **Instructions**: what the model is told. You can change it, and see the whole prompt.

> [!TIP]
> Models can be wrong here too, and small ones often are. Read a comment as a question, not as a verdict.

## Generate Pictures

Describe a picture, and choose its shape and how many you want: up to four.

![Four watercolours of a harbour, one of them large, with the settings at the left.](../images/generate-pictures.webp)

- **Steps**: more take longer. Leave it empty for what is usual for the model.
- **Seed**: the same number with the same settings gives the same picture again.

A test goes on when you close the page. You find the result in **Earlier Runs**. The description is not written into the picture file.

## Generate Video

Describe a short scene. The video has 1 to 5 seconds and no sound, and is saved as WebM.

![A fox in a snowy forest: one picture of a video that a model made.](../images/generate-video.webp)

This takes patience: on an NVIDIA RTX A5000, 2 seconds took about a minute and a half, and 5 seconds about 5 minutes.

On Linux with a card from NVIDIA, Asthra watches the temperature. At 84 °C it halts the program until the card is 10 °C cooler. [ASTHRA_MAX_GPU_TEMPERATURE](../reference/configuration.md) changes that. With other systems and cards, only the protection of the card itself works.

## Ask About a Picture

Choose a picture and ask something about it: what is in it, what is written on it, or what a chart says.

![Two models list what they see in a photo of a street.](../images/ask-picture.webp)

## Detect Objects

Choose up to 20 pictures. The model puts a frame around each object that it knows, and says how certain it is. **Minimum Certainty** hides the doubtful ones at once, without another run. Select a kind to hide or show it.

## Outline Objects

Shows the shape of each object, or, with other models, what each part of the picture is.

![A photo of a street in two versions: the shapes of single objects, and every part of the picture in the colour of its kind.](../images/outline-objects.webp)

## Estimate Depth

Shows what is near and what is far. Move the line on the picture to compare both. The numbers of these models have no unit: they say what is nearer, but not how many metres it is. If a model has near and far the wrong way round, use **Swap Near and Far**.

![A living room, one half as a photo and one half with colours for near and far.](../images/estimate-depth.webp)

## Transcribe Speech

Open a sound file or record yourself, up to 30 minutes. The model writes down what is said, with the times. Select a sentence to hear it.

![Two models wrote down the same recording. The words that they heard differently are underlined.](../images/transcribe.webp)

- With two models, the words that they heard differently are marked.
- **Language**: choose it if the model detects the wrong one. Whisper knows about 100.
- Silence and steady noise are passed over. For music, a model may still make up words.
- The sound stays on your computer.
