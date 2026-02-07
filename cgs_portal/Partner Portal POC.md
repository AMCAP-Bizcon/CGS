# Partner Portal POC

## Proof of Concept Scope
### Goals
* TB (or partner) log in (day1)
* See status of filings (day1)
* Correct errors and resubmit fulfillment (day2)
* See invoices, pay invoices (day3+)
* Outcomes of POC
    * Findings from investigation of POC work items listed below
    * Recommendation for engineering approach
    * High level relative estimation of effort between the options (technically focused and to the extent possible without full requirements) 

### Options to be Considered
1. New user type "Partner" that can see fork of stock pages
2. Custom module based on "Vendor Portal" module
3. Build using existing "Portal" user type with customizations

## POC Work
### Tasks
* [x] Review code of 3rd party module (Vendor Portal) and Odoo Portal module for inspiration
* [x] Test portal functionality with TB (like) data and users
* [x] Can you use odoo components on portal views (like search)?
    * yes, but some may be high refactoring effort
    * uses same templating engine (QWeb)
* [x] Can you add fulfillment status to lines in order view
* [x] Can you add order status to order list --> need requirements for what status or how to translate multiple fulfillment statuses into one order status
* [x] Can you hide buttons so that only orders available in main page
* [?] Can you add 'related info' link to order detail -- Thara to investigate requirements
    * Technical implementation of a link or button is easy
    * Should have high reuse of Fulfillment models
    * View(s)/Template(s) need to be reimplemented with portal layout and framework
    * Was unsuccessful at using existing views/templates in a portal page
    * There are a few things on Fulfillment Detail page that might be larger dev effort to implement in portal
        * Feature parity with web ui look & feel
        * Large amount of data entry
        * Wizard functionality if needed - I believe most of this is only needed for create
        * UI chevrons for status (maybe)
        * File attachments (maybe - portal does have it on order already)
        * If we have to have a template per fulfillment subclass, then 3X dev effort for UI
        * Send Exception Email - Vendor module has send mail example, but still may require larger dev based on complexity 
* [x] User Scenarios
    * Buttons can be hidden, with or without dynamic rules (customization)
    * Partner login can see all orders 
    * User login can see only their orders
    * User can see only fulfillments assigned to them - fulfillment view needs dev and can be implemented this way
    * User can see all fulfillments they have access to and filter on their assignments - can be implemented this way
* [wip] Stretch - Can you add new button & test limits of controls on a new page
    * New button(s) - yes, fairly simple
    * Controls
        * Found and enabled Portal search, filter, sort
        * Web UI controls will not be easy to use directly in portal
        * 3rd Party UI controls? (tbd); 
    * Use a view/template from Web UI in the portal
        * Not easy - although they both use QWeb rendering engine, the Web UI has an additional layer of abstraction
        * Tried a few ways of using the template in a portal page - some thing render, some don't; no automatic ORM;
        * The page lifecycle for portal is different than web
            * Web - action to show view -> view loads template -> template specifies model -> CRUD is built in
            * Portal - custom controller to load data and pass to template -> render template -> template must implement form post to send updates to controller -> controller implements create/update/delete with ORM 


## Results
### Recommendation
Choosing between Option 1 (Web Framework) and Option 3 (Portal Framework) is difficult. On a technical level, the effort and capabilities were covered by the POC and detailed below. However, non-technical factors that are less understood will push the recommendation in one direction or the other. To oversimplify a bit, the recommendations are:

1. Option 3 (Portal Framework) is recommendend if the following apply
    * Need the fastest time to market for Day 1-3 features in scope above.
    * The portal user experience is acceptable.
    * We can minimize data create/update functionality.
    * A combination of "portal users" and "internal users" can be used to provide a subset of users with extra functionality in the web that doesn't exist in the portal.
2. Option 1 (Web Framework) is recommendend if the following apply
    * There's a need for heavy data create/update - for example, feature parity with fulfillment detail pages.
    * New apps/modules that may be added in the future, such as accounting, inventory, project management, etc) will be needed by "portal users".
    * The web user experience is needed by "portal users", either for consistency or just because it is better. 

### Summary Comparison of Portal vs Web

|    | Portal     | Web |
| :--- | :--------- | :--------------- |
| UI - Framework Capabilities | designed for document display - heavy customization for create/update data using html form code | framework provides standard CRUD form processing (built-in editing, validation, model rules, integrated with ORM for CRUD) |
| UI - Experience | less complex / less features / better on small screens | more complex / more feature-rich / not as good on small screens |
| Security Config | complies with model access rights - only order/fulfillment data available | customization/configuration to hide non-fulfillment features |
| Security - Risk of Exposing Data | lower | higher |
| Maintainability | larger amount of custom code, but it's well isolated | less custom code, more configuration, but the changes are not isolated | 
| Effort (small data input/update capability) | lower effort | higher effort | 
| Effort (high data input/update capability) | higher effort | lower effort | 
| Extensibility | Future Odoo releases may improve UX and/or fill functionality gaps<br/>Odoo upgrades will likely be easier | Odoo upgrades will be more complex due to the lack of code isolation |
| Other | possible scalability and security benefits / effort to make future apps/modules available | don't have to maintain or support portal / effort to restrict future apps/modules |


### Assessment Details
1. New user type "Partner" that can see fork of stock pages
    * Effort relative to other options: Higher overall effort - Less development, but much more configuration and testing.
    * CON:  Would require a large effort for security configuration, customization and testing
        * Order of Magnitude: 1521 UI views/templates, 31 user defined filters, 386 menu items, 179 record rules, 900 access rights rules
        * CGS Customizations may not all fully follow access rules - at a minimum, heavy regression testing needed
    * CON: Would probably require new views to be developed, different from existing
    * CON: Higher risk - a missing security check could expose sensitive data
    * CON: More complicated UI for users
    * PRO: Automatic ORM integration makes data entry (create/update) easy
    * PRO: If 'portal' users will eventually need the majority of non-portal functionality (apps/modules), this is less work in the long run - example: accounting, dashboard, pricing, future modules like project or e-commerce
    * PRO: User experience is better than with the portal UI, although it is missing responsive UI for smaller screens

2. Custom module based on "Vendor Portal" module
    * This option is actually a range of options, starting with completely custom (no reuse of any existing components) and ending with extending the Odoo Portal with as much reuse as possible. The later option ends up being the same as Option 3 below. The effort depends how much is reused. Example components that might be reused or extended:
        * Authentication/Authorization and session management
        * User Type 'Portal'
        * Site navigation and layout (header, footer, nav bars)
        * Portal controls (paging, sorting, filtering, search)
        * Site styling
        * Controllers, models & views
            * Quotes(?), Orders, Invoices, Payments 
    * Developing a completely stand-alone portal module (not extending or using Odoo customer portal) —> **Very High Effort**
    * Vendor Portal module is a customization/extension to the Odoo customer portal module - good as a code example/reference if doing option 3 —> **Same as Option 3**

3. **Recommended - Build using existing "Portal" user type with customizations**
    * Effort Relative to Other Options: **Lowest Effort Option assuming data entry scope is low**
    * Since the vendor module is a customization of customer portal, 2 and 3 are mostly the same thing
    * PRO: Using both Portal and Internal users in the same company works - the decider for each user login is what they need access to and the UI they should see
        * CON: Portal users cannot be multi-company
        * PRO: (needs more validation if needed) Internal users can access Portal URL's and see Portal UI, although Odoo is designed for them to be different user logins
        * PRO: Existing portal restricts user to seeing only their quotes/orders
          * PRO: Done by implementation in code, not with internal User Access Groups
          * CON: Does not have the flexibility of dynamically configuring User Access Groups (unless developed)
          * PRO: Does enforce Model Access Rights - example: in custom Fulfillment template, I saw an access error until I added portal user to the Fulfillments group
    * PRO: Existing portal functionality fills most needs mentioned in POC call: (log in, see orders (minus fulfillment info), see invoices, pay invoices)
        +/- Does not give functionality to other apps/modules (accounting, dashboard, pricing, future modules like project or e-commerce, etc)
    * PRO: User Experience
        * PRO: Responsive UI works for mobile/tablet
        * PRO: Simpler UI/Usability for users
    * PRO: Non-Functional
        * PRO: Possible scalability benefit, if portal traffic can be directed to separate instance pool
        * PRO: Allows potential for more secure configuration - internal web accessible only by vpn/internal network/ip/whitelist vs portal accessible from Internet

#### Other Options Considered
1. Use the Website module 
    * Variation of Option 2
    * Intended for building e-comm websites
    * Very high effort
    * Not well suited - different data structures and functionality
2. Use Odoo headless as backed for a completely custom web portal
    * Could accomplish both good user experience, isolation of portal code and use a framework that is good for documents as well as create/update data
    * Much larger development effort and time to market


## Notes

### Implementation Work Identified by POC
This is not a comprehensive list of work needed or a project plan. However, these items identified while investigating POC tasks should provide a good starting point for flushing out a comprehensive list.

#### If Option 1 is Selected 
* New CGS Groups to show/hide each menu option, assign all users as appropriate
* Limit "Portal Users" to only Fulfillments (or Sales + Fulfillments)
* If Sales is available, hide/disable as needed (a guess)
    *  Create Quote button
    *  Edit
    *  Send
    *  Status change buttons
    *  Take Payments
    *  Cancel
    *  All Actions
* Hide Dashboard? Or create new custom dashboard layout? If hide, what is default home page?
* Review all accessible pages for additional things that need to be disabled/hidden

#### If Option 3 is Selected 
* ***! activate link on new user registration doesn't seem to work - verify in TB release***
* Biggest dev effort is probably Fulfillment Detail page, even as a subset of functionality (Day2 feature) 
* Might need a logout button - add menu back dynamically (keeping existing WWI functionality)
* Existing portal customizations in module cgs -- should merge into cgs_portal and consider dynamically keeping some commented out pieces (like menu with logout)
* May want to selectively hide new columns, like fulfillment status - would need something similar to group attribute
* Hide functions that are not wanted: (quote, RFQ, PO)
* Remove 'Powered by Odoo' in page footer
* Corporate Creations logo with WWI company name inserted in t&c footer on customer portal quote (and order)
    * ***! verify not broken for WWI***
    * fix for CC
* Add ability to grant 'CGS Fulfillment' to a Portal only user for permission to see/update/etc fulfillments
* Design for fulfillment views and processing
* Regression testing of existing portal

### Open Questions
* Decide code organization pattern - Odoo puts portal extensions (models, views, controllers, etc) in each module (sale, purchase, etc) - should we do the same?
    * slightly leaning towards recommendation of following the same pattern
    * PRO: Easier to use module-local resources
    * CON: More difficult to find all portal resources
    * PRO: Easier to find all resources for a given model
    * CON: Too much code in one module (cgs_portal) could be overwhelming
* Allow edit account/user contact info (name, email, phone, address)?
* What does 'correct errors' on fulfillment entail?
* Hide Quotations button?
* Hide Messaging?
* Customize portal branding?


### Odoo Best Practices
Odoo types of users
[https://www.odoo.com/forum/help-1/questions-about-users-in-odoo-95009]() 

Odoo User Access Groups & security
[https://odootricks.tips/about/building-blocks/security/user-access-groups/]()

