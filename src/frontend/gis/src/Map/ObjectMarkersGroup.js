import React, { useEffect, useState } from 'react';
import { LayerGroup } from 'react-leaflet';
import { ObjectMarker } from './ObjectMarker';
import api from '../api/api';

function ObjectMarkersGroup() {
  const [provinces, setProvinces] = useState([]);

  useEffect(() => {
    // One request returns every province that has coordinates, with its statistics
    api()
      .GET('/get_provinces')
      .then((response) => setProvinces(response.data))
      .catch((error) => console.error('Error fetching provinces:', error));
  }, []);

  return (
    <LayerGroup>
      {provinces.map((province) => (
        <ObjectMarker key={province.id} province={province} />
      ))}
    </LayerGroup>
  );
}

export default ObjectMarkersGroup;
