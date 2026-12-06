Mumbai Local Railway — Raw Reference Data

Prepared: 6 December 2026
Coverage: Mumbai suburban railway — Central Railway and Western Railway
Purpose: Reference material for a Mumbai Local Train information
assistant
Format: Plain Markdown reference document

  This document is raw reference information arranged by subject. It is
  not divided into RAG chunks and contains no chunk IDs or embedding
  metadata. Operational information can change. The official railway
  timetable and current ticketing terms take precedence over this
  document.

------------------------------------------------------------------------

Mumbai Suburban Railway Network

Mumbai’s suburban railway is operated mainly by Central Railway (CR) and
Western Railway (WR). The network serves Mumbai and surrounding suburban
areas in the Mumbai Metropolitan Region.

The principal suburban corridors are:

  ---------------------------------------------------------------------
  Railway corridor                   Main route / connections
  ---------------------------------- ----------------------------------
  Central Main Line                  CSMT – Dadar – Kurla – Ghatkopar –
                                     Thane – Kalyan; branches beyond
                                     Kalyan towards Kasara and Khopoli

  Western Line                       Churchgate – Mumbai Central –
                                     Dadar – Bandra – Andheri –
                                     Borivali – Vasai Road – Virar –
                                     Dahanu Road

  Harbour Line                       CSMT – Wadala Road – Vashi /
                                     Panvel

  Trans-Harbour                      Thane – Airoli – Rabale – Ghansoli
                                     – Kopar Khairane – Turbhe – Vashi
                                     / Nerul / Panvel

  Uran corridor                      Nerul / Belapur – Seawoods –
                                     Kharkopar – Uran corridor
  ---------------------------------------------------------------------

Not every train operates over the full length of a corridor. Some
services terminate at intermediate stations, operate on branch routes,
or skip selected stations. The current timetable must be checked for
each specific train.

Central Main Line

The Central Main Line connects the CSMT area with major stations
including Byculla, Dadar, Kurla, Ghatkopar, Thane and Kalyan. Beyond
Kalyan, services operate towards Kasara and Khopoli. The destination of
an individual train must be checked; a train on the Central Main Line
does not necessarily run to the end of either branch.

Western Line

The Western Line connects Churchgate with stations including Mumbai
Central, Dadar, Bandra, Andheri, Borivali, Vasai Road, Virar and Dahanu
Road. Services have different terminal stations and stopping patterns.
Fast and slow services do not necessarily stop at the same stations.

Harbour Line

The Harbour Line provides suburban connections from the CSMT area
through the Wadala Road area towards Navi Mumbai, including Vashi and
Panvel services. Check the actual train destination and stopping pattern
before boarding.

Trans-Harbour and Uran corridors

The Trans-Harbour corridor links the Thane side with Navi Mumbai. The
Uran corridor connects parts of the Navi Mumbai suburban network towards
the Uran area. Current operating sections, train frequency and schedules
must be taken from the latest Central Railway timetable and notices.

------------------------------------------------------------------------

Train Types and Railway Terms

Slow local: A slow service generally stops at all or most stations on
its route.

Fast local: A fast service skips selected stations and stops at
designated stations. A passenger must verify that the selected fast
train stops at both the origin and destination.

AC local: An air-conditioned suburban service. Passengers need a ticket
or pass valid for the relevant AC service and class. A standard
second-class ticket should not be assumed to be valid on an AC service.

Up and Down: Timetable direction labels used by the railway. Their
meaning depends on the railway’s defined terminal and timetable
convention. They should not automatically be interpreted as northbound
or southbound. Passenger-facing answers should name the origin and
destination.

12-car / 15-car: Refers to the number of coaches in a train formation.
The platform and stopping position must be checked at the station.

------------------------------------------------------------------------

Train Timings and Timetable Information

Official Western Railway timetable

Western Railway’s suburban timetable page lists a timetable effective 1
May 2026 and links to pocket timetable documents for Down trains, Up
trains, AC EMU services and Dahanu Road EMU services. The page states
that suburban trains may be permitted to leave up to three minutes
before their scheduled departure at en-route stations. At originating
stations, trains leave at the scheduled departure time.

Official timetable page:
https://wr.indianrailways.gov.in/offerings/custom/Mumbai%20Suburban/preview/523

The Western Railway timetable PDF links are published on that page. The
full PDF should be downloaded and ingested directly for complete
station-by-station timings.

Western Railway timetable — example raw entries

The following is a small extract from the official Western Railway Up
timetable effective 1 May 2026. It is an example extract, not the
complete timetable.

  Station          VR 91000   VR 91002   BVI 91004   BYR 92208
  -------------- ---------- ---------- ----------- -----------
  Virar               22:55      23:00           —           —
  Nalla Sopara        23:01      23:06           —           —
  Vasai Road          23:07      23:11           —           —
  Naigaon             23:12      23:16           —           —

All times are in 24-hour format. A dash means that the train does not
serve that station in the displayed timetable extract. Train identifiers
and station times must be rechecked against the latest timetable before
operational use.

Official timetable PDF:
https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777701192855-UP%20PTT%20W.E.F%2001.05.2026.pdf

Central Railway timetable information

Central Railway’s Mumbai Suburban page provides links to its suburban
timetable, AC suburban services, Harbour Line AC services and
Sunday-schedule holiday information. The page currently identifies the
Main Line timetable as effective 5 October 2024 and Harbour Line AC
service information effective 1 May 2026. Because these documents have
different effective dates, they must not be treated as one unified
current timetable.

Official Central Railway Mumbai Suburban page:
https://cr.indianrailways.gov.in/offerings/schemes-and-services/preview/1122

Timetable fields required for a complete train database

A complete timetable dataset should preserve the official train/service
number, train code, railway, corridor, direction, train type, rake
composition, operating days, origin, destination, every station stop,
arrival time, departure time, effective date, superseded date and source
PDF. The complete official PDF tables should be transcribed or extracted
without changing times or train identifiers.

Live running information

A printed timetable gives scheduled timings. It does not establish
whether a train is currently late, cancelled, diverted, short-terminated
or rescheduled. Live status must come from a current official railway
notice or a trusted live-running source. The response should include the
time at which the live information was checked.

Platforms

Platform assignments can change due to operational conditions. Use
station display boards, public announcements or a verified live railway
source. A static timetable should not be used to promise a platform
number.

------------------------------------------------------------------------

AC Local Services

As stated in a Ministry of Railways / Press Information Bureau release
dated 11 February 2026, as of 1 February 2026:

  Railway / corridor               Total services   AC services
  ------------------------------ ---------------- -------------
  Western Railway                           1,410           121
  Central Railway                           1,820            94
  Central Railway Harbour Line                614            14

The release states that the Central Railway Harbour Line figure is
included within Central Railway’s 1,820 services and 94 AC services. Do
not add it again to the Central Railway total.

The same release states that the total of 3,230 EMU local services,
including AC services, was operated by Western and Central Railway as of
1 February 2026. These figures are a dated snapshot, not a live service
count.

Source:
https://www.pib.gov.in/PressReleasePage.aspx?PRID=2226395&lang=2&reg=48

Passengers must hold a valid ticket or season ticket for the relevant AC
service, class and route. A non-AC second-class ticket should not be
assumed to authorise travel in an AC local. Check the current ticketing
terms before travel.

------------------------------------------------------------------------

Tickets and Booking

Unreserved journey tickets

Suburban passengers generally require a valid ticket or pass for the
journey, route and class. Unreserved tickets may be purchased through
authorised railway booking counters and supported official digital
channels. The conditions displayed by the issuing system at the time of
purchase apply.

UTS — Unreserved Ticketing System

UTS is an Indian Railways ticketing system for eligible unreserved
journeys and supported ticket products. The current app/service
determines the ticket products, booking restrictions, payment methods
and cancellation options available to a user.

Official UTS website: https://www.utsonmobile.indianrail.gov.in/

Do not assume that every feature described in an old UTS brochure is
still available in the current application. Check the current service
and its terms.

Central Railway UTS information

A Central Railway UTS / UTS-cum-PRS brochure describes facilities
including suburban and non-suburban journey tickets, return tickets for
Mumbai and Pune suburban sections, journey extensions on Mumbai/Pune
suburban sections, tourist tickets, season tickets, platform tickets and
cancellation facilities. The brochure is a reference document and should
be checked against current UTS terms before using its details as live
policy.

Source PDF:
https://cr.indianrailways.gov.in/uploads/files/1526545053056-UTS%20%26UTS%20Cum%20PRS.PDF

Ticket classes

A ticket or season ticket is valid only for the class and service
conditions for which it was issued. Passengers should not assume that a
lower-class ticket is valid for a higher class or for an AC service. The
class shown on the ticket must match the accommodation used, subject to
railway rules.

Platform tickets

A platform ticket is for eligible non-travelling visitors entering the
station platform area, subject to the conditions and validity printed or
displayed by the railway. It is not a journey ticket and does not
authorise travel on a train. Check the current station price and
validity through the official railway source.

------------------------------------------------------------------------

Season Tickets and Passes

Season ticket overview

A suburban season ticket is a travel entitlement for repeated journeys
over a specified route, class and validity period. It is intended for
regular commuters. The passenger must comply with the route, class,
identity and other conditions associated with the pass.

Season ticket durations

Central Railway’s published UTS brochure lists monthly, quarterly,
half-yearly and yearly season tickets in first and second class.
Availability and conditions can vary by route, class and booking
channel.

  Pass type     Duration description
  ------------- ----------------------------
  Monthly       Monthly season ticket
  Quarterly     Three-month season ticket
  Half-yearly   Six-month season ticket
  Yearly        Twelve-month season ticket

Use the actual validity dates shown by the official booking system. Do
not calculate the expiry date from an assumed calendar convention.

Season ticket renewal

The Central Railway UTS brochure describes renewal up to 10 days in
advance, excluding the date of journey. This is a published brochure
rule and should be verified against the current UTS channel and ticket
conditions before being stated as current.

Route validity

A season ticket is issued for a specified journey section and class.
Passengers should travel within the route and conditions printed on or
associated with the pass. Do not assume a pass permits travel beyond its
authorised destination.

Personal use and identity

A season ticket is a personal travel entitlement and should not be
treated as transferable or shareable. Passengers should carry the
identity document required by the applicable railway conditions and
ensure that pass details correspond to the traveller.

Online Mumbai suburban season tickets through IRCTC

IRCTC publishes special terms for Mumbai suburban season tickets booked
through its internet service. The published terms state that online
booking is for registered users, that booking hours and advance booking
windows apply, and that some categories such as concession tickets and
child tickets are not offered through that online facility.

The same published terms state that cancellation, refund and
modification are not permitted through the internet or counter for
Mumbai suburban season tickets booked through that internet service.
This is specific to the described online product and must not be
generalised to every season ticket issued through every channel.

Official IRCTC terms:
https://contents.irctc.co.in/en/userRegTermsAndConditions.html

------------------------------------------------------------------------

Refund and Cancellation Rules

Refund eligibility depends on the exact ticket product, booking channel,
issue time, journey date, cancellation time and applicable railway
terms. Do not apply reserved-ticket refund rules to suburban unreserved
tickets without checking the relevant rule.

Season ticket refund

Season ticket refunds are governed by specific railway rules and ticket
conditions. Do not promise a refund for an unused or partly used pass,
and do not calculate a prorated refund unless the current official rule
explicitly permits it.

Online Mumbai suburban season ticket cancellation

IRCTC’s published Mumbai suburban season ticket terms state that
cancellation, refund and modification are not permitted through the
internet or counter for season tickets booked through that online
service. This condition is specific to that product and channel.

UTS cancellation

The Central Railway UTS brochure contains cancellation information for
different ticket types. It describes different cancellation windows for
non-suburban and suburban tickets and states conditions relating to
ticket value. Since this is a dated brochure, do not treat its deadlines
as guaranteed current rules. For an individual ticket, use the
cancellation option and terms shown by the current UTS service.

Refund follow-up

A passenger following up on a refund should retain the ticket number or
booking reference, transaction ID, booking date, payment reference and
cancellation confirmation. Refund processing may depend on the booking
platform and payment provider.

Never request a passenger’s OTP, UPI PIN, card PIN, banking password or
other payment credentials.

------------------------------------------------------------------------

Passenger Rules and Safety

Passengers must hold a valid ticket or pass for their route, class and
journey. An expired ticket, a ticket for a different route or a ticket
for a different class may not authorise the journey being undertaken.

Authorised railway staff may inspect tickets and passes. Passengers
should keep the ticket and required identity document available during
travel.

Passengers should follow railway signage, station announcements and
staff instructions. Do not board or alight from a moving train, obstruct
train doors, cross tracks except at authorised crossings, or put
yourself or others at risk while boarding.

For immediate emergencies, contact railway staff or the relevant
emergency service. A chatbot is not an emergency-response service.

------------------------------------------------------------------------

Passenger Questions and Answers

How do I find the next local train?
The origin station, destination station, journey date and approximate
departure time are needed. Check the latest timetable for the correct
railway and line. For delays and cancellations, use live operational
information.

How do I find a fast local?
Check the timetable for a fast service that stops at both the origin and
destination. Not every fast train serves every station.

Can I use a second-class ticket on an AC local?
Do not assume that a second-class ticket is valid on an AC service.
Obtain a ticket or pass valid for the AC service and class.

Can someone else use my season pass?
A season ticket is a personal entitlement. It should not be shared or
transferred to another passenger.

Can I get a refund for an unused pass?
Refund conditions for season tickets are restrictive and depend on the
applicable railway rules and booking channel. Check the current terms
for the exact pass.

What if my train is cancelled?
Check the latest official railway notice. Refund eligibility depends on
the ticket product and booking channel.

Where can I confirm my platform?
Use the live station display board, public announcement or railway
staff. Do not rely on an old timetable for platform information.

What information is needed for a train enquiry?
Origin, destination, journey date, approximate departure time or
arrival-by time, and whether the passenger prefers fast, slow or AC
service.

------------------------------------------------------------------------

Raw Data Sources and Official References

  ------------------------------------------------------------------------------------------------------------------------------
  Information       Official source
  ----------------- ------------------------------------------------------------------------------------------------------------
  Western Railway   https://wr.indianrailways.gov.in/offerings/custom/Mumbai%20Suburban/preview/523
  suburban          
  timetable         

  Western Railway   https://wr.indianrailways.gov.in/wr-view/HQ/Head%20Quarter/1777701192855-UP%20PTT%20W.E.F%2001.05.2026.pdf
  Up timetable PDF  
  (effective 1 May  
  2026)             

  Central Railway   https://cr.indianrailways.gov.in/offerings/schemes-and-services/preview/1122
  Mumbai Suburban   
  information       

  UTS official      https://www.utsonmobile.indianrail.gov.in/
  service           

  Central Railway   https://cr.indianrailways.gov.in/uploads/files/1526545053056-UTS%20%26UTS%20Cum%20PRS.PDF
  UTS brochure      

  IRCTC Mumbai      https://contents.irctc.co.in/en/userRegTermsAndConditions.html
  suburban season   
  ticket terms      

  Ministry of       https://www.pib.gov.in/PressReleasePage.aspx?PRID=2226395&lang=2&reg=48
  Railways / PIB AC 
  local service     
  information       
  ------------------------------------------------------------------------------------------------------------------------------

Source priority

1.  Latest official Central Railway or Western Railway timetable and
    notice.
2.  Current official UTS / IRCTC ticketing terms and fare shown at
    booking.
3.  Ministry of Railways and PIB releases.
4.  Secondary timetable websites only as discovery aids, not as final
    authority.

------------------------------------------------------------------------

Data Limitations

This document contains route descriptions, ticketing reference
information, policy guidance and a small published timetable extract. It
does not contain every train’s complete station-by-station timings, a
complete current fare matrix, every station code, or live delay/platform
data. Those datasets must be imported from the latest official railway
documents or authorised live services. Do not invent missing timings,
fares, train numbers, refund amounts or platform numbers.
