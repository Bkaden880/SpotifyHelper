# Evaluation results

15 prompts, 10 tracks requested per playlist. Model: `openai/gpt-oss-120b`.

Lower violation rate is better; higher judge score (1-10) and unique artists are better.

## All (15 prompts)

| System | Avg tracks | Literal violation rate | Judge score | Unique artists | Avg tokens | Avg seconds |
|---|---|---|---|---|---|---|
| taste_studio | 9.67 | 11.7% | 9.00 | 8.13 | 2366.20 | 8.88 |
| track_search | 10.00 | 58.0% | 3.27 | 8.00 | n/a | n/a |
| user_playlist | 9.33 | 82.2% | 1.86 | 9.29 | n/a | n/a |

## Literal (5 prompts)

| System | Avg tracks | Literal violation rate | Judge score | Unique artists | Avg tokens | Avg seconds |
|---|---|---|---|---|---|---|
| taste_studio | 9.80 | 2.0% | 9.00 | 7.20 | 2736.00 | 9.76 |
| track_search | 10.00 | 46.0% | 4.40 | 7.20 | n/a | n/a |
| user_playlist | 10.00 | 78.0% | 1.20 | 10.00 | n/a | n/a |

## Abstract (5 prompts)

| System | Avg tracks | Literal violation rate | Judge score | Unique artists | Avg tokens | Avg seconds |
|---|---|---|---|---|---|---|
| taste_studio | 10.00 | n/a | 9.00 | 9.80 | 1267.60 | 5.26 |
| track_search | 10.00 | n/a | 3.40 | 8.60 | n/a | n/a |
| user_playlist | 10.00 | n/a | 2.80 | 8.60 | n/a | n/a |

## Mixed (5 prompts)

| System | Avg tracks | Literal violation rate | Judge score | Unique artists | Avg tokens | Avg seconds |
|---|---|---|---|---|---|---|
| taste_studio | 9.20 | 21.3% | 9.00 | 7.40 | 3095.00 | 11.62 |
| track_search | 10.00 | 70.0% | 2.00 | 8.20 | n/a | n/a |
| user_playlist | 8.00 | 87.5% | 1.50 | 9.25 | n/a | n/a |

user_playlist baseline had no readable playlist for 1 prompts (those count as n/a, not zero).

## Literal violations (taste_studio)

- **L02** Hip-hop songs from the 1990s: Gin & Juice - AOL Sessions - Snoop Dogg (year 2007 > 1999)
- **M01** Uplifting 80s synth-pop under 4 minutes: Don't You Want Me - The Human League (4.0 min > 4)
- **M01** Uplifting 80s synth-pop under 4 minutes: Everybody Wants To Rule The World - Tears For Fears (4.2 min > 4)
- **M01** Uplifting 80s synth-pop under 4 minutes: Smalltown Boy - Bronski Beat (5.0 min > 4)
- **M01** Uplifting 80s synth-pop under 4 minutes: I Ran (So Far Away) - A Flock Of Seagulls (5.1 min > 4)
- **M01** Uplifting 80s synth-pop under 4 minutes: Obsession - Animotion (5.6 min > 4)
- **M01** Uplifting 80s synth-pop under 4 minutes: Voices Carry - 'Til Tuesday (4.4 min > 4)
- **M01** Uplifting 80s synth-pop under 4 minutes: Hold Me Now - Thompson Twins (4.8 min > 4)
- **M02** Melancholy folk songs released after 2010: Futile Devices - Sufjan Stevens (year 2010 < 2011)
- **M03** Dreamy shoegaze from the early 1990s: Vapour Trail - Ride (year 2001 > 1994)
- **M05** Dark, atmospheric songs longer than 6 minutes: Ghosts - 2003 Digital Remaster - Japan (4.6 min < 6)

## Short playlists (taste_studio returned fewer than requested)

- **L05** Country songs released after 2015: 9 tracks
- **M02** Melancholy folk songs released after 2010: 6 tracks
