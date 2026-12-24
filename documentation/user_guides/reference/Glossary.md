---
title: Glossary
version: auto
---

## Audio words in plain English

This list explains the audio words used in the AudioSuite-Pro guides. Each entry
says what the word means and when you will meet it.

## How to use this list

- The words are in alphabetical order. Capitals and brackets are ignored when
  sorting, so "BPM" sits under B.
- A definition uses everyday words, and words that have their own entry. If a
  word in a definition is new to you, look it up here.
- A tool name is not an audio word. Where a tool takes its name from an audio
  idea, the idea comes first in the entry.

> **Spelling.** The guides and this list use British English: "normalisation",
> "colour", "artefact". An American spelling of a word is not a separate entry.

## A

| Word | What it means |
| --- | --- |
| AIFF | A file format from Apple that keeps every measurement of the sound. A WAV file and an AIFF file of the same music hold the same sound. |
| album | A set of tracks that a release holds under one name. The album tag stores that name, and the tracks of one album normally share it. |
| album art | The picture that goes with a song, such as its album cover. It can sit inside the music file or as a separate picture file beside it. |
| album artist | The name stored for the whole album, when it is not the same as each track's artist. A compilation holds many artists under one album artist. |
| artist | The person or group who performed a track. The artist tag stores that name, and some files hold a separate album artist too. |
| artwork | The cover picture that goes with an album or a song (see album art). The guides call a picture stored inside a music file embedded artwork. |
| attack | How quickly a control acts after a sound passes its threshold. A short attack on the Refinery's compressor catches the first moment of a hit. |

## B

| Word | What it means |
| --- | --- |
| band | One slice of the frequency range that the EQ turns up or down. The Refinery's EQ holds up to eight bands, and each one has its own centre and width. |
| beat | One regular pulse in a piece of music. BPM counts how many beats pass in a minute. |
| bit depth | The number of steps a file uses to store each measurement of the sound. The converter offers 16, 24 or 32 bits, or float, for a WAV file, and a higher depth keeps quieter details. |
| bitrate | How much data a file uses for each second of sound. A higher number, such as 320 kbps, keeps more detail and makes a larger file. |
| BPM (beats per minute) | The speed of a song. A song at 120 BPM has 120 beats in a minute. |

## C

| Word | What it means |
| --- | --- |
| ceiling | The highest true peak that a limiter lets a file reach. The Refinery's limiter sets one, and a peak above it is turned down. |
| channels (mono and stereo) | The separate streams of sound a file holds, one for each speaker or side. One stream is mono, and two streams are stereo. |
| click | A very short unwanted sound, such as a spike from a dirty record or an old edit. The Pop & Click Remover stage finds these clicks and repairs them. |
| clipping | Damage that happens when a sound is too loud for the file to hold. The loudest parts are cut off flat and the sound turns harsh. |
| codec | The part of a program that turns a sound into a file and back again. Each format uses its own codec, and a player needs the right one to open a file. |
| compressor | A control that turns down the loudest parts of a sound, so the quieter parts are easier to hear. The Refinery's compressor sits in the Dynamics stage, before the limiter. |
| container | The outer file that holds a sound, its format details and its tags. A player must open the container before it can play the music inside. |
| crossfade | A gradual overlap between two pieces of sound. One fades out while the other fades in, and the Audio Joiner uses it at a join. |
| cue sheet | A text file, usually ending in .cue, that lists where each track starts and ends on one long recording. The CD Ripper writes one, and `audiosuite cue split` cuts an image into tracks at its timestamps. |

## D

| Word | What it means |
| --- | --- |
| dB (decibels) | A way to measure how loud a sound is, or how much a setting changes it. The guides print settings in dB, such as a threshold of 3 dB. |
| dBFS (decibels full scale) | A dB figure measured from the loudest level a file can hold, so 0 dBFS is that limit. The Refinery prints thresholds such as -18 dBFS. |
| disc ID | A code worked out from the table of contents of a CD, so an online database can identify that exact disc. The CD Ripper sends it to MusicBrainz. |
| dither | A tiny amount of noise added when a file is saved at a lower bit depth. It hides the small steps that the lower depth would otherwise add. |
| dry run | A test run that shows what a tool would do without changing any file. It still writes its report, and Live Update is the mode that writes. |
| duplicate | A file that holds the same track as another file in the scanned folder or one of its subfolders. The Duplicate Finder compares the sound, so a copy saved in another format can still be a duplicate. |
| duration | How long a piece of music lasts, measured in minutes and seconds. The CD Ripper lists each track's duration before the rip. |
| dynamics | The range between the quiet and loud parts of a sound. The Refinery's Dynamics stage reduces that range, so the quiet parts are easier to hear. |

## E

| Word | What it means |
| --- | --- |
| EQ (parametric EQ) | A control that adds or removes chosen parts of the sound, such as the bass. The Refinery's EQ stage shapes the tone this way. |

## F

| Word | What it means |
| --- | --- |
| fade | A slow change from quiet to loud, or from loud to quiet. A fade-in opens a track gently, and a fade-out closes it the same way. |
| fingerprint | A short code worked out from the sound of a track. The same music gives the same code in another format, so a copy can still be found. |
| FLAC | A file format that stores music without losing any part of it. A FLAC file is smaller than a WAV file of the same music. |
| format | The kind of file that holds a sound, such as MP3 or FLAC, named by the letters at the end of its name. A player needs the right format to open a file. |
| frequency (Hz) | How quickly a sound repeats, counted in hertz, or Hz. A low note has a low frequency, and 1,000 Hz means 1,000 repeats each second. |

## G

| Word | What it means |
| --- | --- |
| gain | How much the tool turns a sound up or down. A higher gain makes the sound louder and a lower gain makes it quieter. |
| genre | The kind of music a track is, such as rock, jazz or classical. The album genre is the one value an album shares. |

## H

| Word | What it means |
| --- | --- |
| hiss | A steady high unwanted sound, such as the noise a tape or a quiet room makes. Noise Reduction can measure it and turn it down. |
| hum | A steady low unwanted sound at 50 Hz or 60 Hz, often from the mains supply. The Refinery's Noise Reduction stage has a Hum Removal option that finds it and notches it out. |

## K

| Word | What it means |
| --- | --- |
| key (in music) | The main note a piece of music is built on. A song in the key of C uses C as its home note. |
| kHz (kilohertz) | A thousand hertz, so 44.1 kHz means 44,100 repeats each second. The guides print a sample rate in kHz, such as 22.05 kHz for analysis. |

## L

| Word | What it means |
| --- | --- |
| level | How loud a sound is at one moment. The guides print a measured level in dB, and a gain control changes it. |
| limiter | A control that stops a sound from going above a chosen level. It catches the peak that the compressor leaves. |
| lossless | A way to store music that keeps every part of the sound. FLAC and WAV files are lossless, and nothing is missing from them. |
| lossy | A way to store music that drops some of the sound to make the file smaller. An MP3 file is lossy, and the dropped parts never come back. |
| loudness | How loud a piece of music sounds to a person. Two files with the same loudness sound equally loud, and LUFS measures it. |
| LUFS (loudness units, full scale) | A way to measure how loud a piece of music sounds to a person. Two songs with the same LUFS number sound as loud as each other. |
| lyrics | The words of a song, which a singer performs. The Lyrics Manager fetches them from a source and writes them into the file's tags. |

## M

| Word | What it means |
| --- | --- |
| M4A (MP4) | A file format from Apple that holds sound and its tags in one file. An M4A file is an MP4 file made for sound, and the guides treat the two alike. |
| metadata | The details stored with a music file, such as the title, the artist and the album. Some details, such as the format and the length, are part of the file itself. |
| MP3 | A file format that drops some of the sound to make the file smaller. Most players open an MP3 file, and the dropped parts never come back. |

## N

| Word | What it means |
| --- | --- |
| noise | Unwanted sound in a recording, such as hiss or hum. Noise Reduction measures that sound and turns it down. |
| normalisation | Changing the loudness of a whole file so it reaches a target level. A quiet track and a loud track then play at the same loudness. |
| Nyquist | The highest frequency a file can hold, which is half its sample rate. A band at or above the Nyquist frequency is refused by the Refinery. |

## O

| Word | What it means |
| --- | --- |
| octave | The gap between one note and the next note of the same name, higher or lower. Each octave doubles the frequency, so 440 Hz becomes 880 Hz one octave up. |
| OGG | A lossy file format for sound. The guides list OGG beside MP3 and Opus, and its files end in .ogg. |
| Opus | A lossy file format for sound. The guides list it with OGG, and the CD Ripper writes it at 320 kbps or lower. |

## P

| Word | What it means |
| --- | --- |
| peak (true peak) | The loudest point in a sound. A true peak is measured the way a player would make the sound, so it can sit above the points stored in the file. |
| pitch | How high or low a sound is. Pitch / Time moves it up or down, and one octave is a doubling of its frequency. |
| playlist | A list that names music files in the order they play. Playlist loudness in the Refinery's Normalise stage gives every file the same target. |

## Q

| Word | What it means |
| --- | --- |
| quick read | The tag read the Tag Editor starts by itself when the Source Music Directory holds files. It fills the Library Grid in pages without a click. |

## R

| Word | What it means |
| --- | --- |
| ratio | How much a compressor turns down a sound that passes its threshold. A ratio of 4:1 turns a part 4 dB over the threshold down to 1 dB over it. |
| recording | One performance of a piece of music, captured as sound. The Duplicate Finder groups files that hold the same recording, even in different formats. |
| reduction | How far a compressor turns the level of a sound down. The Refinery reports the largest reduction it measured, in dB. |
| release | How quickly the Refinery's compressor backs off after a sound falls below its threshold. A release is also one edition of an album, such as the MusicBrainz release candidates the CD Ripper lists. |
| release group | The releases of one album that MusicBrainz groups together, such as a CD edition and a download edition. The Audio Fingerprinter uses it to decide which album a folder holds. |
| replay gain | A number saved with a file that tells the player how much to turn the music up or down. It makes every track play at a similar loudness without changing the sound. |
| rip (ripping) | To copy the music from a CD onto a computer as files. The CD Ripper reads the disc, and a rip of one disc can make one file for each track. |

## S

| Word | What it means |
| --- | --- |
| sample | One measurement of a sound, taken at one moment. A sample rate says how many samples a file holds each second. |
| sample rate | How many times each second a piece of music is measured when it is stored. A CD holds 44,100 samples a second, and a higher rate can hold higher sounds. |
| sidecar | A file that sits beside a music file and holds extra information for it, such as lyrics or a cover picture. A sidecar is not inside the music file, so a tool must know its name to find it. |
| signal | The sound as it travels through a tool, from one stage to the next. A stage that is switched off leaves the signal untouched. |
| silence | A stretch of a recording with no sound, or almost none. Tools can find it, cut it out, or use it to mark where a track starts. |
| spectral repair | Fixing one chosen part of a recording, such as a click or a hum, without changing the rest of the sound. Spectral Repair, the tool, does this to your file. |
| spectrogram | A picture of a sound that shows time from left to right and frequency from bottom to top. Colour shows how loud each part is, and a command can draw one for every file in a folder. |
| stage | One step of a tool's work on a file, with its own settings. The Refinery runs its stages in a fixed order, and a saved preset keeps each stage's settings. |
| stem | One separate part of a song, such as the drums, the bass or the singing, saved as its own file. With stems you can change one part and leave the others alone. |
| stream | Sound as it arrives in a continuous flow, such as one stream inside a playlist file. The Refinery's Stream copy writes a file's own data without turning it back into sound. |
| surround | A channel layout with more than two channels, such as 5.1 for a home cinema. The Channel Tools' Surround downmix folds a 5.1 file into stereo. |

## T

| Word | What it means |
| --- | --- |
| tag | A named piece of information stored inside a music file, such as the artist or the album. One file holds many tags, and the Tag Editor changes the common ones. |
| tempo | The speed of a piece of music, measured in BPM. A tempo marking names that speed in words, such as Allegro for lively and fast. |
| threshold | The level at which a control starts to work. In the Dynamics stage, the compressor turns a sound down only after it passes the threshold. |
| title | The name of a track. The title tag stores that name, and a player shows it while the music plays. |
| track | One song, or one piece of music, inside a file or on a disc. A track number says where it sits in the album. |
| transient | A short, sudden part of a sound, such as the hit of a drum. The Refinery's compressor can hold such a hit down. |
| trim | To cut the start or the end of a recording, or a chosen range from it. The Refinery's Silence Trimmer cuts leading and trailing silence. |

## W

| Word | What it means |
| --- | --- |
| WAV | A file format that keeps every measurement of the sound. A WAV file is larger than an MP3 file of the same music. |
| waveform | A picture of a sound that shows how loud it is at each moment. A flat top on a waveform is a sign of clipping. |
