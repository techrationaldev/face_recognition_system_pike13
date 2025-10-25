"""
Pike13 API Client
Handles all API communication with Pike13 for attendance management
"""

import requests
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dotenv import load_dotenv

load_dotenv()


class Pike13Client:
    """Pike13 API Client for managing attendance and visits"""
    
    def __init__(self, access_token: str = None, business_subdomain: str = None):
        """
        Initialize Pike13 API client
        
        Args:
            access_token: OAuth access token (from .env if not provided)
            business_subdomain: Pike13 business subdomain (e.g., '4smartialarts')
        """
        self.access_token = access_token or os.getenv('PIKE13_ACCESS_TOKEN')
        self.business_subdomain = business_subdomain or os.getenv('PIKE13_BUSINESS_SUBDOMAIN', '4smartialarts')
        self.base_url = f"https://{self.business_subdomain}.pike13.com/api/v2/desk"
        
        if not self.access_token:
            raise ValueError("Pike13 access token is required. Set PIKE13_ACCESS_TOKEN in .env file")
    
    def _get_headers(self) -> Dict[str, str]:
        """Get HTTP headers for API requests"""
        return {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict:
        """
        Make HTTP request to Pike13 API
        
        Args:
            method: HTTP method (GET, POST, PUT, DELETE)
            endpoint: API endpoint (without base URL)
            **kwargs: Additional arguments for requests library
        
        Returns:
            JSON response as dictionary
        """
        url = f"{self.base_url}{endpoint}"
        headers = self._get_headers()
        
        try:
            response = requests.request(method, url, headers=headers, **kwargs)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            print(f"❌ Pike13 API Error: {e}")
            print(f"Response: {response.text}")
            raise
        except Exception as e:
            print(f"❌ Request failed: {e}")
            raise
    
    # ==================== EVENT OCCURRENCES API ====================
    
    def get_event_occurrences(self, 
                             from_date: datetime = None, 
                             to_date: datetime = None,
                             location_ids: List[int] = None,
                             service_ids: List[int] = None,
                             state: str = 'active') -> List[Dict]:
        """
        Get event occurrences (classes/sessions) for a date range
        
        Args:
            from_date: Start date (default: today start)
            to_date: End date (default: today end)
            location_ids: Filter by location IDs
            service_ids: Filter by service IDs
            state: Event state (active, cancelled, etc.)
        
        Returns:
            List of event occurrences
        """
        if not from_date:
            from_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        if not to_date:
            to_date = datetime.now().replace(hour=23, minute=59, second=59, microsecond=999999)
        
        params = {
            'from': from_date.isoformat() + 'Z',
            'to': to_date.isoformat() + 'Z',
            'state': state
        }
        
        if location_ids:
            params['location_ids'] = ','.join(map(str, location_ids))
        if service_ids:
            params['service_ids'] = ','.join(map(str, service_ids))
        
        response = self._make_request('GET', '/event_occurrences', params=params)
        return response.get('event_occurrences', [])
    
    def get_current_events(self, location_id: int = None) -> List[Dict]:
        """
        Get events happening right now
        
        Args:
            location_id: Filter by location ID
        
        Returns:
            List of current event occurrences
        """
        now = datetime.now()
        events = self.get_event_occurrences(
            from_date=now - timedelta(hours=2),
            to_date=now + timedelta(hours=2),
            location_ids=[location_id] if location_id else None
        )
        
        # Filter to events happening right now
        current_events = []
        for event in events:
            start_time = datetime.fromisoformat(event['start_at'].replace('Z', '+00:00'))
            end_time = datetime.fromisoformat(event['end_at'].replace('Z', '+00:00'))
            
            # Check if event is happening now (with 15 min buffer before start)
            if start_time - timedelta(minutes=15) <= now.astimezone() <= end_time:
                current_events.append(event)
        
        return current_events
    
    def get_event_occurrence(self, event_occurrence_id: int) -> Dict:
        """Get specific event occurrence by ID"""
        response = self._make_request('GET', f'/event_occurrences/{event_occurrence_id}')
        return response.get('event_occurrences', [{}])[0]
    
    # ==================== ENROLLMENT ELIGIBILITY API ====================
    
    def check_enrollment_eligibility(self, event_occurrence_id: int, person_id: int) -> Dict:
        """
        Check if a person can enroll in an event
        
        Args:
            event_occurrence_id: Event occurrence ID
            person_id: Person ID to check
        
        Returns:
            Eligibility information with can_enroll, warnings, restrictions
        """
        params = {'person_ids': person_id}
        response = self._make_request(
            'GET', 
            f'/event_occurrences/{event_occurrence_id}/enrollment_eligibilities',
            params=params
        )
        
        eligibilities = response.get('enrollment_eligibilities', [])
        return eligibilities[0] if eligibilities else {
            'person_id': person_id,
            'can_enroll': False,
            'warnings': [],
            'restrictions': ['No eligibility data found']
        }
    
    # ==================== VISITS API (CRUD) ====================
    
    def create_visit(self, 
                    person_id: int, 
                    event_occurrence_id: int,
                    state: str = 'registered',
                    notify_client: bool = True,
                    restrictions: List[str] = None) -> Dict:
        """
        Create a new visit (register attendance)
        
        Args:
            person_id: Person ID
            event_occurrence_id: Event occurrence ID
            state: Visit state (reserved, registered, completed)
            notify_client: Send notification to client
            restrictions: List of restrictions to override (e.g., ['allow_overbooking'])
        
        Returns:
            Created visit object
        """
        payload = {
            'person_id': person_id,
            'event_occurrence_id': event_occurrence_id,
            'state': state,
            'notify_client': notify_client
        }
        
        if restrictions:
            payload['restrictions'] = restrictions
        
        response = self._make_request('POST', '/visits', json=payload)
        visits = response.get('visits', [])
        return visits[0] if visits else None
    
    def get_visit(self, visit_id: int) -> Dict:
        """Get visit by ID"""
        response = self._make_request('GET', f'/visits/{visit_id}')
        visits = response.get('visits', [])
        return visits[0] if visits else None
    
    def get_visits_for_person(self, 
                             person_id: int,
                             from_date: datetime = None,
                             to_date: datetime = None,
                             event_occurrence_id: int = None) -> List[Dict]:
        """
        Get visits for a person
        
        Args:
            person_id: Person ID
            from_date: Start date filter
            to_date: End date filter
            event_occurrence_id: Filter by event occurrence
        
        Returns:
            List of visits
        """
        params = {}
        if from_date:
            params['from'] = from_date.isoformat() + 'Z'
        if to_date:
            params['to'] = to_date.isoformat() + 'Z'
        if event_occurrence_id:
            params['event_occurrence_id'] = event_occurrence_id
        
        response = self._make_request('GET', f'/people/{person_id}/visits', params=params)
        return response.get('visits', [])
    
    def get_visits_for_event(self, event_occurrence_id: int) -> List[Dict]:
        """Get all visits for an event occurrence"""
        response = self._make_request('GET', f'/event_occurrences/{event_occurrence_id}/visits')
        return response.get('visits', [])
    
    # ==================== BOOKINGS / LEASES & CHECK-IN FLOW ====================

    def get_bookings(self, params: Dict = None) -> List[Dict]:
        """
        Get bookings using query params (person_id, event_occurrence_id, etc.)
        """
        response = self._make_request('GET', '/bookings', params=params or {})
        return response.get('bookings', [])

    def create_booking(self, leases: List[Dict], allow_overbook: bool = True) -> Optional[Dict]:
        """
        Create a booking with one or more leases. Each lease should include
        at minimum an 'event_occurrence_id' and a person object: { 'id': person_id }
        Example payload:
            { 'booking': { 'leases': [{ 'event_occurrence_id': 123, 'person': {'id': 456} }] } }
        """
        payload = {
            'booking': {
                'leases': leases,
                'allow_overbook': allow_overbook
            }
        }
        response = self._make_request('POST', '/bookings', json=payload)
        # API may return 'bookings' or a single booking; try both
        if isinstance(response, dict):
            if 'bookings' in response and response['bookings']:
                return response['bookings'][0]
            if 'booking' in response:
                return response['booking']
        return None

    def get_booking_leases(self, booking_id: int) -> List[Dict]:
        """
        Get leases for a booking
        """
        response = self._make_request('GET', f'/bookings/{booking_id}/leases')
        return response.get('leases', [])

    def checkin_person_for_event(self, event_occurrence_id: int, person_id: int) -> Optional[Dict]:
        """
        Robust check-in flow:
        1. Try to find an existing visit for the person for that event and complete it
        2. Fallback: create a booking with a lease for the event+person
        
        Returns the updated visit/booking dict or None on failure.
        """
        # 1) Try existing visits for the person for this event
        try:
            visits = self.get_visits_for_person(person_id, event_occurrence_id=event_occurrence_id)
            if visits:
                for v in visits:
                    vid = v.get('id')
                    state = v.get('state', 'unknown')
                    # Only complete if not already completed
                    if state != 'completed':
                        try:
                            print(f"✓ Completing existing visit (ID: {vid}, state: {state}) for person {person_id}")
                            completed = self.complete_visit(vid)
                            return completed
                        except Exception as e:
                            print(f"⚠ Failed to complete visit {vid}: {e}")
                            continue
                    else:
                        print(f"✓ Visit {vid} already completed for person {person_id}")
                        return v
        except Exception as e:
            print(f"⚠ Error checking visits: {e}")
            pass

        # 2) Fallback: create booking with a lease
        try:
            print(f"🔄 Creating booking+lease for person {person_id} on event {event_occurrence_id}")
            lease = {
                'event_occurrence_id': event_occurrence_id,
                'person': {'id': person_id}
            }
            booking = self.create_booking([lease], allow_overbook=True)
            if booking:
                print(f"✓ Booking created (ID: {booking.get('id')}) for person {person_id}")
                return booking
        except Exception as e:
            print(f"⚠ Pike13 booking creation failed: {e}")
            raise

        print(f"⚠ Unable to check in person {person_id} for event {event_occurrence_id}")
        return None
    
    def get_visit_summary(self, person_id: int) -> Dict:
        """
        Get attendance summary for a person
        Returns first, last, and per-service completed visit times
        
        Args:
            person_id: Person ID
        
        Returns:
            Visit summary with first_visit, last_visit, service_visits
        """
        response = self._make_request('GET', f'/people/{person_id}/visits/summary')
        return response.get('visit_summary', {})
    
    def update_visit(self, visit_id: int, state_event: str) -> Dict:
        """
        Update visit state
        
        Args:
            visit_id: Visit ID
            state_event: State transition event
                - 'complete': Mark as attended
                - 'noshow': Mark as no-show
                - 'late_cancel': Late cancel
                - 'register': Register (machine transition)
                - 'reset': Reset to registered state
        
        Returns:
            Updated visit object
        """
        payload = {
            'visit': {
                'state_event': state_event
            }
        }
        response = self._make_request('PUT', f'/visits/{visit_id}', json=payload)
        visits = response.get('visits', [])
        return visits[0] if visits else None
    
    def complete_visit(self, visit_id: int) -> Dict:
        """Mark visit as completed (attended)"""
        return self.update_visit(visit_id, 'complete')
    
    def mark_no_show(self, visit_id: int) -> Dict:
        """Mark visit as no-show"""
        return self.update_visit(visit_id, 'noshow')
    
    def reset_visit(self, visit_id: int) -> Dict:
        """Reset visit back to registered state"""
        return self.update_visit(visit_id, 'reset')
    
    def delete_visit(self, 
                    visit_id: int,
                    notify_client: bool = True,
                    remove_recurring_enrollment: bool = False) -> bool:
        """
        Delete a visit
        
        Args:
            visit_id: Visit ID
            notify_client: Send notification to client
            remove_recurring_enrollment: Remove from recurring enrollment
        
        Returns:
            True if successful
        """
        params = {
            'notify_client': notify_client,
            'remove_recurring_enrollment': remove_recurring_enrollment
        }
        
        try:
            self._make_request('DELETE', f'/visits/{visit_id}', params=params)
            return True
        except Exception:
            return False
    
    # ==================== PEOPLE API ====================
    
    def get_person(self, person_id: int) -> Dict:
        """Get person details by ID"""
        response = self._make_request('GET', f'/people/{person_id}')
        people = response.get('people', [])
        return people[0] if people else None
    
    def search_people(self, 
                     query: str = None,
                     email: str = None,
                     created_since: datetime = None,
                     updated_since: datetime = None,
                     page: int = None,
                     per_page: int = 100) -> List[Dict]:
        """
        Search for people (with pagination support)
        
        Args:
            query: Search term (name, email, etc.)
            email: Exact email match
            created_since: Filter by creation date
            updated_since: Filter by update date
            page: Page number (if None, fetches all pages)
            per_page: Results per page (max 100)
        
        Returns:
            List of people
        """
        params = {'per_page': per_page}
        
        if query:
            params['query'] = query
        if email:
            params['email'] = email
        if created_since:
            params['created_since'] = created_since.isoformat() + 'Z'
        if updated_since:
            params['updated_since'] = updated_since.isoformat() + 'Z'
        
        # If specific page requested, return just that page
        if page is not None:
            params['page'] = page
            response = self._make_request('GET', '/people', params=params)
            return response.get('people', [])
        
        # Otherwise, fetch all pages
        all_people = []
        current_page = 1
        
        while True:
            params['page'] = current_page
            response = self._make_request('GET', '/people', params=params)
            people = response.get('people', [])
            
            if not people:
                break
            
            all_people.extend(people)
            
            # Check if we have more pages
            total_count = response.get('total_count')
            if total_count and len(all_people) >= total_count:
                break
            
            # If we got less than per_page, we're done
            if len(people) < per_page:
                break
            
            current_page += 1
            print(f"   Fetching page {current_page}... ({len(all_people)} people so far)")
        
        return all_people


# ==================== TESTING ====================

if __name__ == '__main__':
    """Test Pike13 API client"""
    
    print("🔧 Testing Pike13 API Client\n")
    
    try:
        # Initialize client
        client = Pike13Client()
        print("✅ Client initialized successfully\n")
        
        # Test 1: Get current events
        print("📅 Test 1: Getting current events...")
        events = client.get_current_events()
        print(f"✅ Found {len(events)} current events")
        for event in events[:3]:  # Show first 3
            print(f"   - {event.get('name')} (ID: {event.get('id')})")
        print()
        
        # Test 2: Get all people
        print("👥 Test 2: Getting people...")
        people = client.search_people()
        print(f"✅ Found {len(people)} people")
        for person in people[:3]:  # Show first 3
            print(f"   - {person.get('name')} (ID: {person.get('id')})")
        print()
        
        print("✅ All tests passed!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
