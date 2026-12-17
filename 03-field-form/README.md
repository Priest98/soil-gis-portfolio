# Composite soil sampling form

`soil_sampling_form.xlsx` is an XLSForm. It converts without errors in pyxform, the converter ODK and KoboToolbox use.
It has not yet been published to a Survey123 account or used in the field.

- **Sample ID is built from LGA and site number**, and shown on screen to copy onto the bag. Numbers must still be unique within an LGA.
- **Depths are checked**: the bottom must be deeper than the top.
- **Fewer than 10 subsamples shows a warning** but does not block the record.
- **A photo of the labelled bag is required**, so any ID can be traced back later.

To try it: Survey123 Connect > New Survey > From file. In KoboToolbox: New > Upload an XLSForm.
Edit `build_form.py` and run it to change the form.
