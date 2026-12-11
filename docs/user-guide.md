# User manual and demonstration

## Start with a demo account

Run `start.bat demo` and open the displayed server address. In another local terminal run `.venv\Scripts\python -m scripts.manage demo-accounts` to view the donor, NGO, volunteer and administrator sign-ins. Each role opens its own panel. Use **Sign out** in the top bar to return to sign-in and switch accounts. Use separate browser profiles to keep several accounts open together. The initial fictional records show available and near-expiry food, an NGO request, an assigned pickup, community needs and confirmed receipts. The timestamps are relative to the first seed run.

## Complete a donation

1. As the **donor**, choose **New donation**. Enter the food, allergens, storage and packaging. Use the current date in India Standard Time and a future expiry. Set the pickup window to include the current time for this demo. Enter a fictional pickup address and contact. Check the safety declarations. At **Review**, read and accept the **Donor food safety agreement**, then choose **Publish donation**. You can save a draft and accept the agreement later.
2. As the **NGO**, open **Discover food**, select the listing, choose **Accept donation**, and send the acceptance request. A pending organization can open **NGO verification** from the donation page to submit documents for administrator review. The seeded demo NGO is already verified.
3. As the donor, open the listing under **My donations** and accept the request. The approved NGO can use **Call donor** or **Copy phone number** on the pickup card to coordinate handoff. Both parties sign the digital agreement before scheduling pickup.
4. As the NGO, schedule a time inside the allowed window, then assign the demo volunteer. A new volunteer must accept an invitation from their NGO first.
5. As the **volunteer**, open **Assigned pickups** and accept the assignment. The donor can issue a six-digit code during the pickup window. Enter that code and confirm packaging, suitability, storage, quantity and servings under **Verify and collect**. The code is single-use.
6. As the volunteer, choose **Confirm delivery**. As the receiving NGO, open the donation and choose **Confirm receipt**. Enter the actual quantities and verify the receiving checklist.
7. Reopen the completed donation to see the timeline, signed agreement, receipt and review actions. Check **Impact analytics** to see confirmed figures.

For a shorter demo, start with the seeded assigned pickup or completed donations. If the time-sensitive fixtures have expired, create a new donation through the wizard.

## Checks and exceptions

- Save a draft before the details are complete. Use **Repeat donation** to copy a prior listing. Enter new dates and declarations before you publish it.
- If an allocation falls through before pickup, cancel the accepted request. Food with a valid window becomes available for other requests. The earlier agreement remains recorded with a void timestamp.
- Use **Reject unsafe food** if the food condition fails a checklist. The administrator can investigate the incident from **Safety & disputes**.
- During an active allocation, participants can open a dispute from **Report an issue**. The donation stops progressing and the administrator sees the report.
- Use **Food recycling** to find available organic waste partners and record a separate pickup. Contact the partner using the displayed contact details to arrange service.
- In **Settings**, select light, dark or system theme and English, Kannada or Hindi. Dates on donation forms are explicitly expressed in India Standard Time.

## Accessibility and outages

Use the keyboard to move between controls. On narrow screens, open workspace navigation from the menu button. When OpenStreetMap tiles are unavailable, use the coordinate grid, donation list, device location or manual pickup fields to continue. The street map returns when you reopen the map with the tile service available. If the app cannot connect to the backend, confirm the address and make sure the server process is running.
