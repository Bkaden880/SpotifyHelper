# Evaluation results

2 prompts, 10 tracks requested per playlist. Model: `openai/gpt-oss-120b`.

Lower violation rate is better; higher judge score (1-10) and unique artists are better.

## All (2 prompts)

| System | Avg tracks | Literal violation rate | Judge score | Unique artists | Avg tokens | Avg seconds |
|---|---|---|---|---|---|---|
| taste_studio | 10.00 | 5.0% | 10.00 | 9.00 | 1481.50 | 5.90 |
| track_search | 10.00 | 55.0% | 4.00 | 9.50 | n/a | n/a |
| user_playlist | 10.00 | 80.0% | 1.00 | 10.00 | n/a | n/a |

## Literal (2 prompts)

| System | Avg tracks | Literal violation rate | Judge score | Unique artists | Avg tokens | Avg seconds |
|---|---|---|---|---|---|---|
| taste_studio | 10.00 | 5.0% | 10.00 | 9.00 | 1481.50 | 5.90 |
| track_search | 10.00 | 55.0% | 4.00 | 9.50 | n/a | n/a |
| user_playlist | 10.00 | 80.0% | 1.00 | 10.00 | n/a | n/a |

## Literal violations (taste_studio)

- **L02** Hip-hop songs from the 1990s: Gin & Juice - AOL Sessions - Snoop Dogg (year 2007 > 1999)

## Short playlists (taste_studio returned fewer than requested)

- none
