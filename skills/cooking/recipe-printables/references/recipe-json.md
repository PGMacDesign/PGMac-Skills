# recipe.json format

`scripts/render_recipe.py` reads one JSON file. Only `title`, `ingredients` and `steps` are required. Everything else is optional, and the layouts adjust when it's missing: with no photo, the card's front runs the ingredients across the full width in two columns with the notes below them, and the full page drops its photo row.

| Key | Type | Used on | Notes |
|---|---|---|---|
| `title` | string | both | The dish name. Long titles wrap evenly on their own. |
| `meta` | list of `[label, value]` | both | Up to 4 pairs, for example `["Serves", "6"]`, `["Prep", "15 min"]`, `["Bake", "25 min"]`, `["Oven", "375°F"]`. Labels print in the accent color, uppercased. |
| `ingredients` | list of groups | both | `{"group": "For the sauce", "items": [...]}`. `group` is optional (leave it off for the first or only group). An item is `{"qty": "2 cups", "item": "flour, sifted"}` or a plain string for items with no amount ("Salt to taste"). |
| `steps` | list | both | `{"title": "Make the roux", "text": "..."}`, or a plain string. Short titles (2-4 words) make the layout scannable. |
| `notes` | list of sections | both | `{"heading": "Notes", "items": [...]}`. An item is `{"lead": "Sweeter?", "text": "Go up to 1¼ cups sugar."}` (lead prints bold) or a plain string. Use one section per idea: "Notes", "Lighter version", "Make ahead". |
| `photos` | list of paths | both | Relative to the JSON file, or absolute. `photos[0]` is the card's photo, so put the finished dish first. The full page shows the first 3, in order. |
| `card_ingredients`, `card_steps`, `card_notes` | same shapes as above | card only | Shorter wording for the 5x7 card. Leave them out and the card uses the full lists. `"card_notes": []` leaves notes off the card only. |
| `source` | string | both | Prints small at the bottom: a creator, cookbook or URL. |
| `estimated_amounts` | bool | both | Adds a line at the bottom saying the amounts are estimates. Set it whenever you filled in quantities the source didn't give. |
| `file_name` | string | both | Base name for the PDFs. Default: the title with non-alphanumerics replaced by `_`. |
| `theme` | object | both | Hex colors: `accent`, `ink`, `paper`, `muted`, `rule`. Defaults: warm cream paper, dark brown ink, brick-red accent. Edit `assets/recipe.css` to change the defaults for every recipe. |

Output files: `<file_name>_Recipe_Card_5x7.pdf` (2 pages, 7x5 in landscape: front and back) and `<file_name>_Recipe.pdf` (1 page, US Letter).

## Fitting

Each page is sized on its own: text steps down from 100% to 70% until nothing runs past the edge, or, if there's room to spare, up to 120% so a short recipe fills the card. The script prints the scale per page (`text scale: front 0.94, back 1.00` for the card, `page 1.00` for the full page). If a page still overflows at 70%, that layout gets no PDF and the script exits with status 2.

Render with the main lists first; most recipes fit. Add the `card_*` keys when the card doesn't fit or shrinks below about 0.85. To shorten, combine short items into one plain string ("1 tsp cumin · 1 tsp oregano"; an `{qty, item}` object would bold only the first amount), trim step text, and drop asides the full page keeps.

## Example

```json
{
  "title": "Weeknight Black Bean Soup",
  "file_name": "Weeknight_Black_Bean_Soup",
  "meta": [["Serves", "4"], ["Prep", "10 min"], ["Simmer", "20 min"], ["Total", "~35 min"]],
  "photos": ["bowl.jpg", "sauteing.jpg"],
  "ingredients": [
    {"items": [
      {"qty": "2 tbsp", "item": "olive oil"},
      {"qty": "1", "item": "yellow onion, diced"},
      {"qty": "3 cloves", "item": "garlic, minced"},
      {"qty": "1 tsp", "item": "ground cumin"},
      {"qty": "1 tsp", "item": "dried oregano"},
      {"qty": "2 cans (15 oz)", "item": "black beans, drained and rinsed"},
      {"qty": "4 cups", "item": "vegetable stock"},
      "Salt and pepper to taste"
    ]},
    {"group": "To top", "items": ["Sour cream, chopped cilantro, lime wedges"]}
  ],
  "card_ingredients": [
    {"items": [
      {"qty": "2 tbsp", "item": "olive oil"},
      {"qty": "1", "item": "onion, diced"},
      {"qty": "3 cloves", "item": "garlic"},
      "1 tsp cumin · 1 tsp oregano",
      {"qty": "2 cans", "item": "black beans, rinsed"},
      {"qty": "4 cups", "item": "stock"},
      "Salt & pepper"
    ]}
  ],
  "steps": [
    {"title": "Soften the onion", "text": "Warm the oil in a pot over medium heat and cook the onion until soft, about 6 minutes."},
    {"title": "Bloom the spices", "text": "Stir in the garlic, cumin and oregano and cook until fragrant, about 1 minute."},
    {"title": "Simmer", "text": "Add the beans and stock, bring to a boil, then simmer 15 minutes."},
    {"title": "Blend half", "text": "Blend about half the soup until smooth, stir it back in, and season to taste."}
  ],
  "notes": [
    {"heading": "Make ahead", "items": [
      {"lead": "Keeps 4 days", "text": "in the fridge. It thickens as it sits, so loosen it with a splash of stock."}
    ]}
  ],
  "source": "Family recipe",
  "estimated_amounts": false
}
```
